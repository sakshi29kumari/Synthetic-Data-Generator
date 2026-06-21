from faker import Faker
import random

fake = Faker()

SPECIALTIES = [
    "Oncology",
    "Cardiology",
    "Neurology",
    "Endocrinology",
    "Primary Care",
    "Rheumatology"
]

REGION_CODES = {
    "Northeast": "NE",
    "Southeast": "SE",
    "Midwest": "MW",
    "West": "WE"
}


def generate_hcp(count, region, specialties=None):
    hcp_data = []
    region_code = REGION_CODES.get(region, "RG")
    if not specialties:
        specialties = SPECIALTIES
    for i in range(count):
        hcp = {
            "hcp_id": f"HCP{i+1:06}",
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
            "specialty": random.choice(specialties),
            "segment": random.randint(1, 10),
            "region": region,
            "territory": f"{region_code}-{random.randint(1,20):02}",
            "target_flag": random.choice([True, False])
        }
        hcp_data.append(hcp)
    return hcp_data