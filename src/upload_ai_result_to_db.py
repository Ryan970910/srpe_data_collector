import pandas as pd
from providers.cpt_price_list_ai_orm import CptPriceListAi
from pathlib import Path
import math
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
from providers import DatawhConnector
import xlwings as xw
from time import sleep


db_config = {
    "library": {
        "oracle_client_path": "C:\\tools\\oracle\\instantclient_21_6"
    },
    "database": {
        "datawh": {
            "dialect": "oracle",
            "sql_driver": "cx_oracle",
            "host": "shkcorpdb20",
            "port": "1521",
            "userid": "",
            "passwd": "",
            "passkey": "reg_tran.datawh.prod.shkp",
            "dbname": "DATAWH",
            "service_name": "datawh.hk.shkp.com",
            "enabled": True,
            "dev_mode": False,
            "max_records": 500000
        },
        "import_db_pip":{
            "dialect": "oracle",
            "sql_driver": "cx_oracle",
            "host": "shkcorpdb20",
            "port": "1521",
            "userid": "PIP_USER_01",
            "passkey": "pip_user_01.datawh.prod.shkp",
            "dbname": "DATAWH",
            "service_name": "datawh.hk.shkp.com",
            "enabled": True,
            "dev_mode": True,
            "max_records": 500000
        },
        "da_user":{
            "dialect": "oracle",
            "sql_driver": "cx_oracle",
            "host": "shkcorpdb20",
            "port": "1521",
            "userid": "DA_USER",
            "passwd": "da_user.datawh.prod.shkp",
            "passkey": "da_user.datawh.prod.shkp",
            "dbname": "DATAWH",
            "service_name": "datawh.hk.shkp.com",
            "enabled": True,
            "dev_mode": True,
            "max_records": 500000
        }                              
    }
}


def clean_nan_and_nat(dict_list):
    return [
        {
            k: None if (isinstance(v, float) and math.isnan(v)) or v is pd.NaT or v == 'nan' else v
            for k, v in d.items()
        }
        for d in dict_list
    ]
    
def number_list_input_window():
    result = [None]

    def process_input():
        text = entry.get().strip()
        if not text:
            messagebox.showwarning("Input required", "Please enter numbers")
            return
        try:
            numbers = [x.strip() for x in text.split(",")]
            result[0] = numbers
            root.after(1200, root.destroy)
        except ValueError:
            messagebox.showerror("Invalid input", "Please enter only numbers separated by commas")

    def center_window():
        root.update_idletasks()
        width = root.winfo_width()
        height = root.winfo_height()
        x = (root.winfo_screenwidth() // 2) - (width // 2)
        y = (root.winfo_screenheight() // 2) - (height // 2)
        root.geometry(f"{width}x{height}+{x}+{y}")

    root = tk.Tk()
    root.title("Dev Id List Input")
    root.geometry("400x180")           # initial size
    root.withdraw()                    # hide until centered
    root.after(0, center_window)       # center after geometry is known
    root.deiconify()                   # show window

    tk.Label(root, text="Enter dev id (comma separated):").pack(pady=10)

    entry = tk.Entry(root, width=40)
    entry.pack(pady=5)
    entry.focus()

    tk.Button(root, text="Submit", command=process_input).pack(pady=10)

    result_label = tk.Label(root, text="")
    result_label.pack(pady=10)

    root.protocol("WM_DELETE_WINDOW", root.destroy)

    root.mainloop()

    return result[0]

da_user_connector = DatawhConnector(db_config['database']['da_user'], db_config['library'], True, True)

# -------------------------------------------------------
# NEW: Excel recalc helper (robust, no Application.Calculation)
# -------------------------------------------------------
def recalc_and_save_with_excel(xlsx_paths):
    """
    Open each workbook in Excel, force full recalculation (and cache),
    save, and close. Skips Excel temp/lock files like '~$...xlsx'.
    """
    if not xlsx_paths:
        return

    app = xw.App(visible=False, add_book=False)
    try:
        # Reduce UI noise and speed up
        app.display_alerts = False
        app.screen_updating = False

        for p in xlsx_paths:
            try:
                if p.name.startswith('~$'):
                    continue

                # Open without updating external links to avoid prompts
                wb = app.books.open(str(p), update_links=False, read_only=False)

                try:
                    # Some builds benefit from a short pause before rebuild
                    sleep(0.2)

                    # Ensure a thorough recalculation
                    wb.api.ForceFullCalculation = True
                    wb.api.Application.CalculateFullRebuild()

                    # Give background calc (if any) time to complete
                    sleep(0.2)

                    wb.save()
                finally:
                    wb.close()
            except Exception as e:
                # Don't stop entire batch on a single workbook failure
                print(f"[WARN] Failed to recalc/save '{p.name}': {e}")
    finally:
        app.quit()

# ----------------------------------------
# Main
# ----------------------------------------
if __name__ == "__main__":
    da_user_connector = DatawhConnector(
        db_config['database']['da_user'],
        db_config['library'],
        True,
        True
    )

    dev_id_list = number_list_input_window()

    for dev_id in dev_id_list:
        download_path = Path(
            rf'\\shknapsvm03\corpi\COMMON\To Operation Team\1st hand property update\website\srpe.gov.hk\{dev_id}\price_list\ai_result'
        )

        # Collect Excel files (skip Excel lock files)
        result_file_list = sorted(
            p for p in download_path.glob("*.xlsx") if not p.name.startswith('~$')
        )

        if not result_file_list:
            print(f"[INFO] No .xlsx files found for dev_id={dev_id} at {download_path}")
            continue

        # 1) Force Excel to compute formulas & cache values
        recalc_and_save_with_excel(result_file_list)

        # 2) Read cached values; data_only=True ensures values (not formula text) if the cache exists
        df = pd.concat(
            (
                pd.read_excel(
                    f,
                    engine="openpyxl",
                    engine_kwargs={"data_only": True}  # prefer cached values over formulas
                )
                for f in result_file_list
            ),
            ignore_index=True
        )

        # 3) Transform -> dicts -> clean -> lower keys
        upload_result = df.to_dict('records')
        upload_result = clean_nan_and_nat(upload_result)
        upload_result = [{k.lower(): v for k, v in d.items()} for d in upload_result]

        # 4) Coerce/parse fields
        for row in upload_result:
            # issue_date can be dd/mm/YYYY or YYYY-mm-dd
            if row.get('issue_date') is not None:
                val = row['issue_date']
                if isinstance(val, (datetime, )):
                    row['issue_date'] = val.date()
                else:
                    try:
                        row['issue_date'] = datetime.strptime(val, '%d/%m/%Y').date()
                    except Exception:
                        row['issue_date'] = datetime.strptime(val, '%Y-%m-%d').date()

            # Ensure string fields
            for key in ('price_list_no', 'block', 'flat', 'floor'):
                if key in row and row[key] is not None:
                    row[key] = str(row[key])

        # 5) Upload
        print("Upload data to database")
        da_user_connector.create_and_update_objects(upload_result, CptPriceListAi)
        print("Data upload done")