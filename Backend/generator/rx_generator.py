import random

PRODUCTS = [
    "Product A",
    "Product B",
    "Product C"
]


def generate_rx(hcp_data, products=None):
    rx_data = []
    rx_counter = 1
    periods = [
        "2026-01",
        "2026-02",
        "2026-03"
    ]
    if not products:
        products = PRODUCTS
    for hcp in hcp_data:
        for product in products:
            for period in periods:
                trx = random.randint(20, 200)
                nrx = random.randint(1, trx)
                rx = {
                    "rx_id": f"RX{rx_counter:06}",
                    "hcp_id": hcp["hcp_id"],
                    "product": product,
                    "period": period,
                    "trx": trx,
                    "nrx": nrx,
                    "units": trx * random.randint(1, 3)
                }
                rx_data.append(rx)
                rx_counter += 1
    return rx_data