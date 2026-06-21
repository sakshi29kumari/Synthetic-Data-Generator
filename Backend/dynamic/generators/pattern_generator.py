counter = 1

def generate(field):

    global counter

    value = f"{field['prefix']}-{counter:04}"

    counter += 1

    return value