import pandas as pd
import zipfile
import os

def create_csv(data, filename):
    df = pd.DataFrame(data)
    df.to_csv(filename, index=False)
    return filename

def create_combined_export(data_dict, batch_id):
    """
    Create a ZIP file containing all datasets (HCP, RX, REP)
    data_dict should have keys: "hcp", "rx", "rep_activity"
    """
    zip_filename = f"{batch_id}_pharma_data.zip"
    
    with zipfile.ZipFile(zip_filename, 'w') as zipf:
        # Export HCP data
        if data_dict.get("hcp"):
            hcp_filename = f"{batch_id}_hcp.csv"
            df_hcp = pd.DataFrame(data_dict["hcp"])
            df_hcp.to_csv(hcp_filename, index=False)
            zipf.write(hcp_filename, arcname="HCP.csv")
            os.remove(hcp_filename)
        
        # Export RX data
        if data_dict.get("rx"):
            rx_filename = f"{batch_id}_rx.csv"
            df_rx = pd.DataFrame(data_dict["rx"])
            df_rx.to_csv(rx_filename, index=False)
            zipf.write(rx_filename, arcname="RX.csv")
            os.remove(rx_filename)
        
        # Export REP data
        if data_dict.get("rep_activity"):
            rep_filename = f"{batch_id}_rep.csv"
            df_rep = pd.DataFrame(data_dict["rep_activity"])
            df_rep.to_csv(rep_filename, index=False)
            zipf.write(rep_filename, arcname="REP_Activity.csv")
            os.remove(rep_filename)
    
    return zip_filename

def create_custom_export(data, batch_id, dataset_name):
    """
    Create a single CSV file or a ZIP file containing custom data (multi-table or single table)
    """
    clean_name = "".join(c for c in dataset_name if c.isalnum() or c in ("-", "_")).strip()
    if not clean_name:
        clean_name = "custom_dataset"
    
    if isinstance(data, dict):
        # Multi-table schema! Zip them.
        zip_filename = f"{batch_id}_{clean_name}.zip"
        with zipfile.ZipFile(zip_filename, 'w') as zipf:
            for table_name, rows in data.items():
                clean_table_name = "".join(c for c in table_name if c.isalnum() or c in ("-", "_")).strip()
                temp_filename = f"{batch_id}_{clean_name}_{clean_table_name}.csv"
                df = pd.DataFrame(rows)
                df.to_csv(temp_filename, index=False)
                zipf.write(temp_filename, arcname=f"{clean_table_name}.csv")
                os.remove(temp_filename)
        return zip_filename
    else:
        # Single flat table. CSV file.
        filename = f"{batch_id}_{clean_name}.csv"
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False)
        return filename