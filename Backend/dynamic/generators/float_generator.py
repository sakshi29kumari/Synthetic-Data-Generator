import random

def generate(field):

    return round(
        random.uniform(
            field["min"],
            field["max"]
        ),
        2
    )