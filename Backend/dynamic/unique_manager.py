generated_values = {}

def reset():
    global generated_values
    generated_values = {}

def is_unique(field_name, value):

    if field_name not in generated_values:
        generated_values[field_name] = set()

    if value in generated_values[field_name]:
        return False

    generated_values[field_name].add(value)
    return True