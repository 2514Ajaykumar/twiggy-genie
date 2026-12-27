"""Create a private throwaway PostgreSQL cluster. Never use the application database."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException


def exercise(url):
    os.environ["DATABASE_URL"] = url
    from app.models.base import Base
    from app.models.catalog import Restaurant, Dish
    from app.models.user import User, UserProfile
    from app.models.commerce import Cart, CartItem, Order, OrderItem, OrderStatusEvent
    from app.models.confirmation import CheckoutConfirmation
    from app.services.checkout import preview_order, place_order, CheckoutError, token_hash
    from app.api.cart import update_item
    from app.api.profile import update_profile
    from app.schemas.commerce import CartQuantityRequest
    from app.schemas.profile import ProfileUpdateRequest

    engine = create_engine(url, connect_args={"options": "-c lock_timeout=5s -c statement_timeout=10s"})
    Session = sessionmaker(engine, expire_on_commit=False, autoflush=False)
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        db.add(
            Restaurant(
                id="R",
                name="Test",
                city="Bengaluru",
                cuisine="Test",
                description="",
                lat=13,
                lng=77,
                rating=4,
                open_hours={},
                is_open=True,
                price_band=1,
            )
        )
        db.flush()
        db.add(
            Dish(
                id="D",
                restaurant_id="R",
                name="Test",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=[],
                price=150,
                prep_minutes=5,
                rating=4,
            )
        )
    for case in ["same", "different", "cart", "profile", "rollback"]:
        uid = uuid4()
        with Session() as db:
            u = User(
                id=uid, email=str(uid) + "@example.invalid", password_hash="unused", full_name="Test"
            )
            u.profile = UserProfile(
                city="Bengaluru",
                delivery_address="Test address",
                latitude=13,
                longitude=77,
                diet="veg",
                allergens=[],
                default_budget=500,
            )
            db.add(u)
            db.flush()
            cart = Cart(user_id=uid, restaurant_id="R", request_allergens=[])
            db.add(cart)
            db.flush()
            db.add(CartItem(cart_id=cart.id, dish_id="D", quantity=1))
            db.commit()
            token = preview_order(db, u)["confirmation_id"]
            second = token
            if case == "different":
                # The normal preview invalidates older tokens. Inject a second valid binding
                # in this cluster only to exercise the stronger simultaneous-valid-token case.
                source = db.query(CheckoutConfirmation).filter_by(user_id=uid).one()
                second = secrets.token_urlsafe(32)
                db.add(
                    CheckoutConfirmation(
                        token_hash=token_hash(second),
                        **{
                            k: getattr(source, k)
                            for k in (
                                "user_id",
                                "cart_id",
                                "cart_version",
                                "profile_version",
                                "canonical_fingerprint",
                                "total",
                                "delivery_address",
                                "request_constraints",
                                "approval_stage",
                                "expires_at",
                            )
                        },
                    )
                )
                db.commit()
        barrier = Barrier(2, timeout=12)
        pids = set()

        def worker(index):
            with Session() as db:
                user = db.get(User, uid)
                pids.add(db.scalar(text("SELECT pg_backend_pid()")))
                barrier.wait()
                try:
                    if index and case == "cart":
                        update_item("D", CartQuantityRequest(quantity=2), user, db)
                        return "updated"
                    if index and case == "profile":
                        update_profile(ProfileUpdateRequest(diet="jain"), user, db)
                        return "profile"
                    return place_order(db, user, second if index else token)["status"]
                except CheckoutError as exc:
                    return exc.code
                except HTTPException as exc:
                    return str(exc.status_code)

        if case == "rollback":

            class Injected(Exception):
                pass

            def fail(*args):
                raise Injected()

            event.listen(OrderItem, "after_insert", fail)
            try:
                with Session() as db:
                    try:
                        place_order(db, db.get(User, uid), token)
                    except Injected:
                        pass
                    else:
                        raise AssertionError("fault did not fire")
            finally:
                event.remove(OrderItem, "after_insert", fail)
            outcomes = ["rolled back"]
        else:
            with ThreadPoolExecutor(2) as pool:
                outcomes = list(pool.map(worker, [0, 1]))
            assert len(pids) == 2
        with Session() as db:
            orders = db.query(Order).filter_by(user_id=uid).all()
            cart = db.query(Cart).filter_by(user_id=uid).one()
            items = db.query(CartItem).filter_by(cart_id=cart.id).all()
            tokens = db.query(CheckoutConfirmation).filter_by(user_id=uid).all()
            consumed = [c for c in tokens if c.consumed_at]
            assert len(orders) == len(consumed) == outcomes.count("PLACED") <= 1
            if case in ("same", "different"):
                assert (
                    len(orders) == 1
                    and outcomes.count("CONFIRMATION_CONSUMED" if case == "same" else "CART_EMPTY") == 1
                )
            if case == "profile":
                assert (
                    outcomes[1] == "profile"
                    and db.query(UserProfile).filter_by(user_id=uid).one().profile_version == 2
                )
                assert outcomes[0] in ("PLACED", "STALE_CONFIRMATION")
            if case == "cart":
                assert set(outcomes) in ({"PLACED", "404"}, {"STALE_CONFIRMATION", "updated"})
            if orders:
                order = orders[0]
                assert (
                    order.total == 150
                    and consumed[0].order_id == order.id
                    and not cart.active
                    and not items
                )
                assert db.query(OrderItem).filter_by(order_id=order.id).one().quantity == 1
                assert (
                    db.query(OrderStatusEvent).filter_by(order_id=order.id).one().new_status == "PLACED"
                )
            else:
                assert (
                    cart.active and len(items) == 1 and items[0].quantity == (2 if case == "cart" else 1)
                )
                assert tokens[0].order_id is None and bool(tokens[0].invalidated_at) == (
                    case != "rollback"
                )
            assert (
                db.query(OrderItem).count()
                == db.query(Order).count()
                == db.query(OrderStatusEvent).count()
            )
            print(case, outcomes, "orders", len(orders), "verified", flush=True)
    engine.dispose()


from contextlib import contextmanager

@contextmanager
def temporary_postgres():
    with tempfile.TemporaryDirectory(prefix="twiggy-pg-") as tmp:
        path = Path(tmp)
        cluster = path / "cluster"
        password = secrets.token_hex(24)
        secret = path / "pw"
        secret.write_text(password, encoding="ascii")

        def run(*cmd):
            subprocess.run(cmd, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        run(
            "initdb",
            "-D",
            str(cluster),
            "-U",
            "tester",
            "--auth=scram-sha-256",
            "--pwfile=" + str(secret),
            "--encoding=UTF8",
            "--locale=C",
        )
        secret.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        run(
            "pg_ctl",
            "-D",
            str(cluster),
            "-l",
            str(path / "server.log"),
            "-o",
            f"-p {port} -h 127.0.0.1 -c timezone=UTC",
            "-w",
            "start",
        )
        try:
            url = f"postgresql+psycopg://tester:{password}@127.0.0.1:{port}/postgres"
            yield url
        finally:
            run("pg_ctl", "-D", str(cluster), "-m", "fast", "-w", "stop")

if __name__ == "__main__":
    with temporary_postgres() as url:
        if any(flag in sys.argv for flag in ("--benchmark", "--smoke", "--groq")):
            os.environ["DATABASE_URL"] = url
            os.environ["TWIGGY_TEMP_PG"] = "1"
            from app.models import user, catalog, commerce, confirmation, chat
            from app.db.session import engine
            from app.models.base import Base
            from seed import seed

            Base.metadata.create_all(engine)
            counts = seed()
            assert counts == (120, 3000)
            engine.dispose()
            smoke = "--smoke" in sys.argv
            if "--groq" in sys.argv:
                script = "groq_smoke.py"
            else:
                script = "chat_mcp_smoke.py" if smoke else "benchmark.py"
            if smoke:
                os.environ["CONTROLLED_SMOKE_PORT"] = "8022"
            if script == "groq_smoke.py":
                import runpy

                runpy.run_path(str(Path(__file__).with_name(script)), run_name="__main__")
                sys.exit(0)
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name(script))],
                capture_output=True,
                text=True,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            print(result.stdout, flush=True)
        else:
            exercise(url)
