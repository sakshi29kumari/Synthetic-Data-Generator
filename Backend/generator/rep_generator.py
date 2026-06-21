import random
from faker import Faker

fake = Faker()

CHANNELS = [
    "In-person",
    "Virtual",
    "Phone",
    "Email"
]

PRODUCTS = [
    "Product A",
    "Product B",
    "Product C"
]


def generate_rep_activity(hcp_data, products=None, start_date=None, end_date=None):
    rep_calls = []
    call_counter = 1
    if not products:
        products = PRODUCTS
    for hcp in hcp_data:
        num_calls = random.randint(1, 5)
        for _ in range(num_calls):
            # Generate call date within start_date and end_date
            if start_date and end_date:
                call_date = str(fake.date_between(start_date=start_date, end_date=end_date))
            else:
                call_date = str(fake.date_between(start_date="-180d", end_date="today"))
                
            call = {
                "call_id": f"CALL{call_counter:06}",
                "rep_id": f"REP{random.randint(1,20):04}",
                "hcp_id": hcp["hcp_id"],
                "call_date": call_date,
                "channel": random.choice(CHANNELS),
                "product": random.choice(products),
                "samples_dropped": random.randint(0,20),
                "duration_min": random.randint(1,60)
            }
            rep_calls.append(call)
            call_counter += 1
    return rep_calls