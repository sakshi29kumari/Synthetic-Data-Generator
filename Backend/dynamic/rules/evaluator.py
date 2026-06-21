def evaluate(rule,row):

    field,op,value=rule.split()

    value=float(value)

    current=row[field]

    if op=="<":

        return current<value

    if op==">":

        return current>value

    if op=="==":

        return current==value

    return False