import logging
import logging.config
import os
from typing import Dict, Iterable, Tuple
import sys
import json
from pathlib import Path
from collecter import CopilotAutomatorTester
from argparse import ArgumentParser
from utils import get_app_config
from providers import DatawhConnector
import shutil
from selenium.webdriver.common.by import By
import re
import datetime as dt
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk
from typing import Optional, Tuple, List, Dict, Any




parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--web_data_config", type=str, help="specify web data config file")
parser.add_argument("--run_ui_enabled", type=str, default=None, help="Trigger UI")



class DataEntryApp:

    def __init__(self, title: str = "Data Entry Form"):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.resizable(False, False)

        # State variables
        self.start_date_var = tk.StringVar()
        self.end_date_var = tk.StringVar()
        self.pid_var = tk.StringVar()
        self.price_list_var = tk.StringVar()

        # Result container
        self.last_submission: Optional[Dict[str, Any]] = None

        # Build UI
        self._build_ui()

        self._center_window()

        # Handle graceful close (X button)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- Public API ----------
    def run(self) -> Optional[Dict[str, Any]]:
        """
        Start the UI. Returns the submitted dict if the user clicks Submit,
        otherwise None if the window is closed without a valid submission.
        """
        try:
            self.root.mainloop()
        finally:
            try:
                self.root.destroy()
            except tk.TclError:
                pass
        return self.last_submission

    # ---------- Internal helpers ----------
    def _build_ui(self):
        pad = {'padx': 10, 'pady': 8}
        main = ttk.Frame(self.root, padding=14)
        main.grid(sticky="nsew")

        # Downloaded Date
        ttk.Label(main, text="Start Date (DD/MM/YYYY)").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(main, textvariable=self.start_date_var, width=36).grid(row=2, column=1, **pad)

        ttk.Label(main, text="End Date (DD/MM/YYYY)").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(main, textvariable=self.end_date_var, width=36).grid(row=3, column=1, **pad)

        # Device ID
        ttk.Label(main, text="PID").grid(row=4, column=0, sticky="w", **pad)
        ttk.Entry(main, textvariable=self.pid_var, width=36).grid(row=4, column=1, **pad)

        # Price List No
        ttk.Label(main, text="Price List No").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(main, textvariable=self.price_list_var, width=36).grid(row=5, column=1, **pad)

        # Buttons
        btns = ttk.Frame(main)
        btns.grid(row=6, column=0, columnspan=2, pady=(6, 2))
        ttk.Button(btns, text="Submit", command=self._on_submit).grid(row=0, column=0, padx=6)
        ttk.Button(btns, text="Clear", command=self._clear_fields).grid(row=0, column=1, padx=6)
        ttk.Button(btns, text="Close", command=self._on_close).grid(row=0, column=2, padx=6)

    
    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        if not w or not h:
            # Fallback minimal geometry if sizes not computed yet
            w, h = 420, 260
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw // 2) - (w // 2)
        y = (sh // 2) - (h // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    @staticmethod
    def _parse_date(date_str: str) -> Optional[dt.date]:
        try:
            return dt.datetime.strptime((date_str or "").strip(), "%d/%m/%Y").date()
        except ValueError:
            return None

    def _validate(self) -> Tuple[bool, List[str], Dict[str, Any]]:
        start_date_str = self.start_date_var.get().strip()
        end_date_str = self.end_date_var.get().strip()
        pid = self.pid_var.get().strip()
        price_list_no = self.price_list_var.get().strip()

        errors: List[str] = []

        start_d = self._parse_date(start_date_str)
        end_d = self._parse_date(end_date_str)

        if start_d:
            if not end_d:
                errors.append("End Date is required when Start Date is provided")
        
        pid_required = bool(price_list_no)
        if pid_required:
            if not pid:
                errors.append("PID is required when Price List No is provided")
            elif not pid.isdigit():
                errors.append("PID must be numeric.")
        else:
            if pid and not pid.isdigit():
                errors.append("PID must be integer")


        data: Dict[str, Any] = {}
        if not errors:
            data = {
                "start_date": str(start_d.strftime("%Y-%m-%d")) if start_d else '',
                "end_date": str(end_d.strftime("%Y-%m-%d")) if end_d else '',
                "pid": str(int(pid)) if pid else '',
                "price_list_no": price_list_no if pid else '',
                "submitted_at": dt.datetime.now().isoformat(timespec="seconds"),
            }

        return (len(errors) == 0, errors, data)

    def _on_submit(self):
        ok, errors, data = self._validate()
        if not ok:
            messagebox.showerror("Validation Error", "\n".join(errors), parent=self.root)
            return
        self.last_submission = data
        messagebox.showinfo("Success", "Data submitted successfully!", parent=self.root)
        self.root.quit()

    def _clear_fields(self):
        self.date_var.set("")
        self.pid.set("")
        self.price_list_var.set("")

    def _on_close(self):
        self.last_submission = self.last_submission or None
        self.root.quit()



BY_MAP = {
    "id": By.ID,
    "css": By.CSS_SELECTOR,
    "xpath": By.XPATH,
    "name": By.NAME,
    "tag": By.TAG_NAME,
    "class": By.CLASS_NAME,
    "link_text": By.LINK_TEXT,
    "partial_link_text": By.PARTIAL_LINK_TEXT,
}


args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'copilot_automator_logging.conf')
    logging.config.fileConfig(log_file)
    logger = logging.getLogger(__name__)
    logger.info('Main starts')
    
    web_data_config_file = 'web_data_config.json'
    if args.web_data_config is not None:
        web_data_config_file = args.web_data_config
        
    logger.info('Get App Config')
    app_config_file = args.app_config_file    
    
    config_path = os.path.join(os.getcwd(), 'src', 'config')
    db_config, smtp_config, log_config_file = get_app_config(config_path, app_config_file)

    web_data_config_file = os.path.join(app_path, 'src', 'config', web_data_config_file)
    if not os.path.exists(web_data_config_file):
        logger.info(
            f"Web data config file {web_data_config_file} doesn't exist. Program exit.")
        sys.exit()

    with open(web_data_config_file, encoding='utf-8-sig') as f:
        web_data_config = json.load(f)

    
    selectors: dict[str, Tuple[str, str]] = {}
    for key, spec in web_data_config['copilot'].get("selectors", {}).items():
        by = BY_MAP[spec["by"].lower()]
        selectors[key] = (by, spec["value"])

    web_data_config['copilot']["_selectors"] = selectors

    datawh_connector = DatawhConnector(db_config['database']['datawh'], db_config['library'], True, True)
    da_user_connector = DatawhConnector(db_config['database']['da_user'], db_config['library'], True, True)
    logger.info('Connect DB succeeds')
    
    if args.run_ui_enabled:
        app = DataEntryApp()
        result = app.run()
    else:
        result = None

    rc_connector = CopilotAutomatorTester(web_data_config, logger, datawh_connector, da_user_connector, result)

    if rc_connector.check_browser_available():
        processed_pid = rc_connector.open_copilot()
        
        rc_connector.upload_result_to_db(processed_pid)
        print('hello')
                  
    logger.info('Main ends')