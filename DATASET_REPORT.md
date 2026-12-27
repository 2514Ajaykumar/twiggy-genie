# Dataset Validation Report

Validated with `python scripts/validate_dataset.py` on 2026-12-26.

## Measured Results

| Check | Result |
|---|---:|
| Restaurants (JSON) | 120 |
| Restaurants (CSV) | 120 |
| Dishes (JSON) | 3000 |
| Dishes (CSV) | 3000 |
| Evaluation intents | 40 |
| Duplicate restaurant IDs | 0 |
| Duplicate dish IDs | 0 |
| Missing restaurant fields | 0 |
| Missing dish fields | 0 |
| Dish foreign-key errors | 0 |
| JSON/CSV restaurant count match | Yes |
| JSON/CSV dish count match | Yes |
| JSON/CSV restaurant normalized fields match | Yes |
| JSON/CSV dish normalized fields match | Yes |
| Invalid spice-level records | 0 |
| Invalid price records | 0 |

## Distribution

### Cities

| City | Restaurants |
|---|---:|
| Bengaluru | 20 |
| Chennai | 20 |
| Delhi | 20 |
| Hyderabad | 20 |
| Mumbai | 20 |
| Pune | 20 |

### Dish diet categories

| Category | Count |
|---|---:|
| veg | 2032 |
| egg | 193 |
| nonveg | 775 |

### Spice levels

| Level | Count |
|---|---:|
| 0 | 430 |
| 1 | 535 |
| 2 | 648 |
| 3 | 698 |
| 4 | 502 |
| 5 | 187 |

### Declared allergens

| Allergen | Dish occurrences |
|---|---:|
| dairy | 860 |
| egg | 255 |
| gluten | 732 |
| peanut | 372 |
| shellfish | 191 |
| soy | 375 |
| tree nut | 348 |

## Validation Notes

- JSON is the primary seeding source.
- Original IDs are preserved.
- Cities, dish categories, and allergen values match the declared schema.
- Enhanced pattern scanning found instruction-like or availability/address/confirmation manipulation patterns in restaurant IDs `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, and `R118`. These findings are reported without using keyword detection as a security boundary.
- CSV and JSON counts are consistent. The current script checks counts and foreign keys; Phase 1 should expand range/type and JSON/CSV field consistency checks.

## Evaluation Assumptions

- Delivery ETA uses preparation time plus Haversine travel time.
- Travel speed is assumed to be 25 km/h and can be replaced by an environment setting.
- Evaluation users without a supplied address use the city-center coordinates documented in `ARCHITECTURE.md`.
- No delivery fees or taxes are fabricated; until explicitly implemented, prices are the sum of server-side dish prices.
