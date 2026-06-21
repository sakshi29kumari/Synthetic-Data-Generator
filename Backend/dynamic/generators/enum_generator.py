import random

def generate(field):

    values = field["values"]

    weights = field.get("weights")

    if weights:

        return random.choices(
            values,
            weights=weights,
            k=1
        )[0]

    return random.choice(values)