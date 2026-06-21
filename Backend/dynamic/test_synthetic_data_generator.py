import os
from faker import Faker
import pandas as pd
import random

class SyntheticDataGenerator:
    def __init__(self, locale='en_US'):
        # Faker object initialize karte hain (Aap 'hi_IN' Hindi/India ke liye bhi use kar sakte hain)
        self.fake = Faker(locale)
        
    def generate_user_data(self, num_records=100):
        """Dynamic tarike se synthetic user profile data generate karne ke liye function"""
        print(f"[Generating]: {num_records} synthetic records banaye ja rahe hain...")
        
        synthetic_data = []
        
        for i in range(1, num_records + 1):
            record = {
                "User_ID": f"USER_{1000 + i}",
                "Name": self.fake.name(),
                "Email": self.fake.email(),
                "Phone_Number": self.fake.phone_number(),
                "Address": self.fake.address().replace('\n', ', '),  # New lines ko remove karne ke liye
                "Job_Title": self.fake.job(),
                "Company": self.fake.company(),
                "Salary_INR": random.randint(400000, 2500000),  # Random salary range
                "Join_Date": self.fake.date_between(start_date='-5y', end_date='today').strftime('%Y-%m-%d')
            }
            synthetic_data.append(record)
            
        # Data ko DataFrame mein convert karte hain taaki process karna aasan ho
        df = pd.DataFrame(synthetic_data)
        return df

    def save_data(self, df, filename="synthetic_users.csv", file_type="csv"):
        """Generated data ko CSV ya Excel file mein save karne ke liye"""
        if df.empty:
            print("[Error]: Save karne ke liye koi data nahi hai.")
            return
        
        if file_type.lower() == "csv":
            df.to_csv(filename, index=False)
            print(f"[Success]: Data successfully save kiya gaya: '{filename}'")
        elif file_type.lower() in ["excel", "xlsx"]:
            filename = filename.replace(".csv", ".xlsx") if filename.endswith(".csv") else filename
            df.to_excel(filename, index=False, engine='openpyxl')
            print(f"[Success]: Data successfully save kiya gaya: '{filename}'")
        else:
            print("[Error]: Unsupported file type! Kripya 'csv' ya 'excel' chunein.")

# --- Code ko run karne ka tarika (Example) ---
if __name__ == "__main__":
    # 1. Generator ka object banayein (Indian context ke liye 'en_IN' use kiya hai)
    generator = SyntheticDataGenerator(locale='en_IN')
    
    # 2. 50 Synthetic records generate karein
    df_synthetic = generator.generate_user_data(num_records=50)
    
    # 3. Console par shuruati 5 records print karke dekhein
    print("\n--- Shuruati 5 Synthetic Records ---")
    print(df_synthetic.head())
    print("-" * 50)
    
    # 4. Data ko CSV file mein save karein
    generator.save_data(df_synthetic, filename="synthetic_output.csv", file_type="csv")
    
    # 5. Data ko Excel file mein bhi save karke dekhein
    generator.save_data(df_synthetic, filename="synthetic_output.xlsx", file_type="excel")