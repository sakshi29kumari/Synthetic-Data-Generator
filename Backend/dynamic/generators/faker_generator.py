from faker import Faker
import random

fake = Faker()

def generate_name(field):
    return fake.name()

def generate_email(field,row):

    parent=field.get("depends_on")

    if parent and parent in row:

        name=row[parent]

        email=name.lower()

        email=email.replace(" ",".")

        number=random.randint(1,999)

        return f"{email}{number}@gmail.com"

    return fake.email()

def generate_phone(field):
    return fake.phone_number()

def generate_city(field):
    return fake.city()

def generate_country(field):
    return fake.country()

def generate_company(field):
    return fake.company()

def generate_address(field):
    return fake.address()