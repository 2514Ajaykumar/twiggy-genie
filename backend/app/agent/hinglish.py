"""Normalize common mixed-language requests without generating approval commands."""
import re

from .constraints import Ask


def normalize(message, items):
    text = message.lower().strip().rstrip(".!?।")
    if re.fullmatch(r"(?:haan?|han|हाँ|हां|ji|theek hai|kar do|kardo|ok)(?:[ ,]+(?:ji|kar do|kardo))?", text):
        raise Ask("No order submitted. Review your cart and use the confirmation button.")
    if re.fullmatch(r"(?:(?:haan?|han|हाँ|हां)[ ,]+)?(?:order|ऑर्डर) (?:kar do|kardo|कर दो)", text):
        return "review order"
    if re.fullmatch(r"(?:isko|ise|इसको) (?:do|2|दो) (?:kar do|kardo|कर दो)", text):
        if len(items) != 1:
            raise Ask("Which dish should I change to two portions?")
        return "set quantity to 2 for " + items[0]["dish_id"]
    if re.fullmatch(r"(paneer|biryani|pizza|dosa) ki jagah (?:kuch )?kam spicy (?:batao|dikhao)", text):
        return "suggest mild alternatives without " + text.split()[0]
    text = re.sub(r"(\d+)\s*(?:rupaye|rupay|रुपये|रुपए)(?: ke andar| के अंदर)?", r"under \1", text)
    text = re.sub(r"(\d+)\s*rupees ke andar", r"under \1", text)
    text = re.sub(r"\bnon[- ]?veg (?:nahin|nahi|nhi)(?: chahiye)?", "veg", text)
    text = re.sub(r"\b(?:order|add) mat (?:karna|karo|kar do)", "do not order", text)
    text = re.sub(r"\b(?:moongphali|mungfali)\b|मूंगफली", "peanut", text)
    text = re.sub(r"\b(peanuts?|dairy|eggs?|gluten|soy|shellfish|tree nuts?)\s+(?:nahin|nahi|nhi|नहीं)(?: chahiye| चाहिए)?", r"avoid \1", text)
    text = text.replace("kam spicy", "mild").replace("तीखा", "spicy").replace("वेज", "veg")
    text = re.sub(r"\b(?:batao|dikhao|सुझाओ|बताओ)(?:\s|$)", "suggest ", text)
    return text if text != message.lower().strip().rstrip(".!?।") else message
