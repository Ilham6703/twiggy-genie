
def normalize_allergen(value: str) -> str:
    value = value.strip().lower().replace("-", "_").replace(" ", "_")

    aliases = {
        "peanuts": "peanut",
        "groundnut": "peanut",
        "groundnuts": "peanut",
        "tree_nuts": "tree_nut",
        "nuts": "tree_nut",
        "dairy": "milk",
        "eggs": "egg",
    }

    return aliases.get(value, value)


def is_dish_safe(dish, user) -> bool:
    diet = (user.diet or "").strip().lower()

    if diet == "veg" and dish.veg_type != "veg":
        return False

    if diet == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly:
            return False

    if diet == "eggetarian" and dish.veg_type == "nonveg":
        return False

    user_allergens = {
        normalize_allergen(a)
        for a in (user.allergens or [])
        if a
    }

    dish_allergens = {
        normalize_allergen(a)
        for a in (dish.allergens or [])
        if a
    }

    if user_allergens.intersection(dish_allergens):
        return False

    return True
