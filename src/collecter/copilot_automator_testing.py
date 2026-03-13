import logging
from sqlalchemy import text
import time
import os
import sys
import pandas as pd
import traceback
import glob
from typing import Dict
from logging import Logger
from utils import Notification
from tenacity import retry, wait_fixed, stop_after_attempt, after_log
from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, StaleElementReferenceException
from webdriver_manager.firefox import GeckoDriverManager
from providers.srpe_orm import *
from providers import DatawhConnector
import pyautogui
from pathlib import Path
import pyperclip
import unicodedata
from providers.cpt_price_list_ai_orm import CptPriceListAi
import math
import shutil
from openpyxl import load_workbook
import xlwings as xw
from utils.credential import get_secure_credential

pyautogui.FAILSAFE = False


class CopilotAutomatorTester:
    def __init__(self, web_data_config: Dict, logger: Logger, datawh_connector: DatawhConnector, da_user_connector, manual_input, notification: Notification=None):
        self.driver = None
        # self.logger = logging.getLogger(__name__)
        self.logger = logger
        self.web_data_config = web_data_config
        self.datawh_connector = datawh_connector
        self.da_user_connector = da_user_connector
        self.manual_input = manual_input
        self.notification = notification
        self.browser_options = Options()
        self.browser_path = None
        self.browser_name = self.web_data_config['selenium']['driver'].lower() if self.web_data_config else None
        
        self.__step_wait_time = self.web_data_config['selenium']['web_browser']['step_wait_time'] if self.web_data_config else None
        self.__page_wait_time = self.web_data_config['selenium']['web_browser']['page_wait_time'] if self.web_data_config else None       
        self.__page_max_wait_time = self.web_data_config['selenium']['web_browser']['page_max_wait_time'] if self.web_data_config else None

    def check_browser_available(self):
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            for path in self.web_data_config['selenium']['web_browser']['firefox']['paths']:
                self.browser_path = path.format(user_login=os.getlogin())
                if os.path.exists(self.browser_path):
                    return True
        
        return False   
       
    def open_selenium(self):
        func_name = sys._getframe().f_code.co_name
     
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            self.browser_options.binary_location = self.browser_path
            self.browser_options.set_preference("dom.webdriver.enabled", False)
            self.browser_options.set_preference("useAutomationExtension", False)
            self.browser_options.set_preference("general.useragent.override", "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0")
            self.browser_options.set_preference("dom.webnotifications.enabled", False)
            self.browser_options.set_preference("dom.push.enabled", False)
            self.browser_options.set_preference("profile", r'C:\Users\ryanchen\AppData\Local\Mozilla\Firefox\Profiles\spugebtw.default-release')
            try:
                self.driver = webdriver.Firefox(options=self.browser_options)           
            except Exception as err:
                err_msg = err
                err_traceback = traceback.format_exc()
                self.logger.error(f'{func_name}: Error: {err_msg}')
                self.logger.error(f'{func_name}: Traceback: {err_traceback}')
                
                # install webdriver if not installed before
                self.logger.info(f'{func_name}: Try to install firefox driver')
                self.driver = webdriver.Firefox(options=self.browser_options, service=FirefoxService(GeckoDriverManager().install()))                
            
        
        self.driver.set_page_load_timeout(self.web_data_config['selenium']['web_browser']['timeout'])
        self.driver.set_window_size(
            self.web_data_config['selenium']['web_browser']['window']['width'], self.web_data_config['selenium']['web_browser']['window']['height'])

    def close_selemium(self):
        self.driver.close()
        self.driver.quit()
        
    @retry(wait=wait_fixed(5), 
        stop=stop_after_attempt(3),  
        after=after_log(logger, logging.INFO))        
    def get_page(self, url):
        func_name = sys._getframe().f_code.co_name

        try:
            return self.driver.get(url)
        except Exception as e:
            self.reload_url = True
            self.logger.info(f'{func_name}: Error for Retry URL {url}: {e.message}')
            raise e
    
    
    def find_unit_paths(self, record: Dict) -> tuple[Path, Path]:
        dev_id = str(record["dev_id"])
        doc_type = str(record["doc_type"])
        target_stem = Path(record["file_name"]).stem
        updated_target_stem = dev_id + '_' + target_stem
        csv_dir = Path(self.web_data_config['copilot']['root_path'] +'\\' + dev_id + '\\' + doc_type  + '\\' "csv")
        remark_dir = Path(self.web_data_config['copilot']['root_path'] + '\\' + dev_id + '\\' + doc_type + '\\' "remark")

        # robust globbing with pathlib
        csv_matches = list(csv_dir.glob(f"{target_stem}.csv"))
        xlsx_matches = list(remark_dir.glob(f"{updated_target_stem}.xlsx"))

        if not csv_matches:
            raise FileNotFoundError(f"CSV not found for: {csv_dir / (target_stem + '.csv')}")
        if not xlsx_matches:
            raise FileNotFoundError(f"Excel not found for: {remark_dir / (updated_target_stem + '.xlsx')}")

        return csv_matches[0], xlsx_matches[0]


    def nfc(self, path: Path) -> str:
        return unicodedata.normalize("NFC", str(path))

    def wait_click(self, locator: tuple):
        return WebDriverWait(self.driver, self.web_data_config['copilot']['timeouts']['default_wait']).until(EC.element_to_be_clickable(locator))


    def navigate_and_login(self,manual_input=None) -> None:
        self.open_selenium()
        self.driver.get(self.web_data_config['copilot']['login_url'])

        time.sleep(15)

        cred = get_secure_credential(self.web_data_config['copilot']['auth']['alias'], None)
        user_name = cred.username
        login_pw = cred.password

        email_field = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.ID, "i0116")))
        email_field.clear()    
        email_field.send_keys(user_name)
        email_field.send_keys(Keys.RETURN)
        
        time.sleep(15)

        password_field = WebDriverWait(self.driver, 5).until(
            EC.element_to_be_clickable((By.ID, "i0118"))
        )
        password_field.send_keys(login_pw)
        password_field.send_keys(Keys.RETURN)
        time.sleep(15)



    def open_upload_dialog(self) -> None:
        add_file_button = self.wait_click(self.web_data_config['copilot']['_selectors']["plus_menu_button"])
        add_file_button.click()

        upload_menu_item = self.wait_click(self.web_data_config['copilot']['_selectors']["upload_menu_item"])
        upload_menu_item.click()


    def try_direct_file_input(self, file_path: Path) -> bool:
        try:
            file_input = WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located(self.web_data_config['copilot']['_selectors']["file_input"])
            )
            # Some apps hide the input; Selenium can still send keys to it
            file_input.send_keys(self.nfc(file_path))
            return True
        except Exception:
            return False


    def upload_via_os_dialog(self, file_path: Path) -> None:
        time.sleep(0.4)  # small delay to ensure dialog has focus
        pyperclip.copy(self.nfc(file_path))
        time.sleep(0.05)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.05)
        pyautogui.press('enter')


    def upload_file(self,file_path: Path) -> None:
        # self.open_upload_dialog()

        if not self.try_direct_file_input(file_path):
            self.upload_via_os_dialog(file_path)

        # Wait a little for upload to complete or the UI to reflect the file; adjust as needed
        time.sleep(2)
    
    def clean_nan_and_nat(self, dict_list):
        return [
            {
                k: None if (isinstance(v, float) and math.isnan(v)) or v is pd.NaT or v == 'nan' else v
                for k, v in d.items()
            }
            for d in dict_list
        ]
    
    def check_empty_str(self,value):
        return value is None or value.strip() == ''

    def open_copilot(self):
        filter_dev_ids,filter_download_date,filter_price_list_no = '', '', ''
        if self.manual_input:
            if not self.check_empty_str(self.manual_input['pid']):
                query = f"""select dev_id from SRPE_DEV
                           where pid in ({self.manual_input['pid']})"""
                with self.datawh_connector.engine.connect() as connection:
                    rs = connection.execute(text(query))
                    rs_dict = rs.mappings().all()
                
                dev_id = []
                for obj in rs_dict:
                    dev_id.append(dict(obj))
                dev_ids_str = ', '.join(str(d['dev_id']) for d in dev_id)
                filter_dev_ids = f"and dev_id in {dev_ids_str}"
            if not self.check_empty_str(self.manual_input['start_date']) and not self.check_empty_str(self.manual_input['end_date']):
                filter_download_date = f"and trunc(create_at) >= DATE '{self.manual_input['start_date']}' and trunc(create_at) <= DATE '{self.manual_input['end_date']}'"
            if not self.check_empty_str(self.manual_input['price_list_no']):
                filter_price_list_no = f"and price_list_no = '{self.manual_input['price_list_no']}'"

            query = f"""select * from srpe_dev_doc
                       where doc_type = 'price_list' {filter_dev_ids} {filter_download_date} {filter_price_list_no} """
        else:
            query = """select * from srpe_dev_doc
                    where doc_type = 'price_list' and trunc(create_at) = trunc(sysdate)"""
        
        with self.datawh_connector.engine.connect() as connection:
            rs = connection.execute(text(query))
            rs_dict = rs.mappings().all()
        
        res_dict = []
        for obj in rs_dict:
            res_dict.append(dict(obj))

        processed_dev_id = []
        max_retries = self.web_data_config['copilot'].get('max_retries', 3)
        between_uploads = self.web_data_config['copilot']['timeouts']['between_uploads']
        wait_download_seconds = self.web_data_config['copilot'].get('timeouts', {}).get('download_wait', 10)

        for record in res_dict:
            retries = 0
            success = False

            while retries < max_retries and not success:
                try:
                    self.logger.info(f"Starting attempt {retries+1}/{max_retries} for dev_id={record.get('dev_id')}, price_list={record.get('price_list_no')}")
                    self.navigate_and_login()
                    time.sleep(5)

                    csv_path, xlsx_path = self.find_unit_paths(record)
                    self.logger.info(f'Processing {csv_path}')
                    self.upload_file(csv_path)
                    self.upload_file(xlsx_path)

                    time.sleep(between_uploads)

                    with open(self.web_data_config['copilot']['promt_selection']['general'], encoding='utf-8', newline="") as f:
                        content = f.read()

                    # Paste prompt and send
                    # pyperclip.copy(content)
                    # time.sleep(0.05)
                    # pyautogui.hotkey('ctrl', 'v')
                    # time.sleep(0.05)
                    # pyautogui.press('enter')
                    editable = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located(
                        (By.ID, "m365-chat-editor-target-element")
                    ))
                    
                    self.driver.execute_script(r"""
                    (function(el, text) {
                    // Split into lines preserving empty lines
                    const lines = text.split(/\r\n|\n|\r/);

                    function preserveEdgeSpaces(s) {
                        // Replace leading spaces with &nbsp;
                        const leading = s.match(/^\s+/);
                        const trailing = s.match(/\s+$/);
                        let mid = s;
                        if (leading) {
                        const count = leading[0].length;
                        mid = '\u00A0'.repeat(count) + mid.slice(count);
                        }
                        if (trailing) {
                        const count = trailing[0].length;
                        mid = mid.slice(0, mid.length - count) + '\u00A0'.repeat(count);
                        }
                        // Replace consecutive double spaces inside with NBSP to avoid collapsing (optional)
                        mid = mid.replace(/  /g, '\u00A0 ');
                        return mid;
                    }

                    // Build HTML with <br> and NBSP-preserved edges
                    const html = lines.map(line => {
                        const safe = preserveEdgeSpaces(line)
                        .replace(/&/g, '&amp;')
                        .replace(/</g, '&lt;')
                        .replace(/>/g, '&gt;');
                        return safe || ''; // keep empty lines
                    }).join('<br>');

                    // Set HTML
                    el.innerHTML = html;

                    // Fire events so the app detects changes
                    el.dispatchEvent(new InputEvent('input', {bubbles: true, cancelable: true, inputType: 'insertText'}));
                    el.dispatchEvent(new Event('change', {bubbles: true}));
                    el.focus();
                    })(arguments[0], arguments[1]);
                    """, editable, content)

                    # Wait for Copilot to generate the result before looking for download
                    # You had 300s; keep or tune as needed
                    time.sleep(300)

                    # Try to locate the download link
                    wait = WebDriverWait(self.driver, wait_download_seconds)
                    download_link = wait.until(
                        EC.element_to_be_clickable(
                            (By.CSS_SELECTOR, '[data-testid="markdown-reply"] a[download]')
                        )
                    )
                    # Scroll and click
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'});", download_link
                    )
                    download_link.click()

                    self.logger.info(f'{download_link.text} has been downloaded')
                    time.sleep(20)

                    success = True  # mark success
                    # Update processed list only on success
                    if record.get('dev_id') not in processed_dev_id:
                        processed_dev_id.append(record['dev_id'])

                except TimeoutException:
                    # No download link found in time
                    retries += 1
                    self.logger.warning(
                        f"No download link found for dev_id={record.get('dev_id')}, price_list={record.get('price_list_no')} "
                        f"(attempt {retries}/{max_retries}). Retrying..."
                    )
                    # Optional backoff
                    time.sleep(min(5 * retries, 30))
                    # If the page is stale or session is bad, consider refresh or full relogin
                    try:
                        self.driver.refresh()
                        time.sleep(2)
                    except Exception as e:
                        self.logger.debug(f"Refresh failed: {e}")

                except StaleElementReferenceException:
                    # Element references went stale, retry the whole attempt
                    retries += 1
                    self.logger.warning(
                        f"Stale element when trying to click download for dev_id={record.get('dev_id')}, price_list={record.get('price_list_no')}. "
                        f"Retrying attempt {retries}/{max_retries}..."
                    )
                    time.sleep(min(5 * retries, 30))

                except Exception as e:
                    # Unexpected error -> decide to retry or abort
                    retries += 1
                    self.logger.exception(
                        f"Unexpected error for dev_id={record.get('dev_id')}, price_list={record.get('price_list_no')} on attempt {retries}: {e}"
                    )
                    time.sleep(min(5 * retries, 30))

            # Clean up driver after the record is fully processed or exhausted retries
            try:
                self.driver.quit()
            except Exception:
                pass

            if not success:
                self.logger.error(
                    f"Failed to get a download for dev_id={record.get('dev_id')}, price_list={record.get('price_list_no')} after {max_retries} attempts."
                )

        return processed_dev_id

        # for record in res_dict:
        #     self.navigate_and_login()

        #     time.sleep(5)

        #     csv_path, xlsx_path = self.find_unit_paths(record)
        #     self.logger.info(f'Processing {csv_path}')
        #     self.upload_file(csv_path)
        #     self.upload_file(xlsx_path)

        #     time.sleep(self.web_data_config['copilot']['timeouts']['between_uploads'])

        #     with open(self.web_data_config['copilot']['promt_selection']['general'], encoding='utf-8') as f:
        #         content = f.read()
            
        #     pyperclip.copy(content)
        #     time.sleep(0.05)
        #     pyautogui.hotkey('ctrl', 'v')
        #     time.sleep(0.05)
        #     pyautogui.press('enter')
        #     time.sleep(300)

        #     download_link = WebDriverWait(self.driver, 10).until(
        #         EC.element_to_be_clickable(
        #             (By.CSS_SELECTOR, '[data-testid="markdown-reply"] a[download]')
        #         )
        #     )
        #     self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", download_link)
        #     download_link.click()

        #     self.logger.info(f'{download_link.text} has been downloaded')
        #     time.sleep(20)

        #     self.driver.quit()

        #     if record['dev_id'] not in processed_dev_id:
        #         processed_dev_id.append(record['dev_id'])

        # return processed_dev_id

    def upload_result_to_db(self, processed_dev_id):
        download_path = Path.home() / "Downloads"

        for dev_id in processed_dev_id:
            self.logger.info(f"Processing dev_id: {dev_id}")
            csv_files = sorted(Path(download_path).glob(f"{dev_id}*.xlsx"))
            
            app = xw.App(visible=False, add_book=False)
            try:
                for p in csv_files:
                    wb = app.books.open(p)
                    wb.api.Application.CalculateFullRebuild()
                    wb.save()
                    wb.close()
            finally:
                app.quit()

            df = pd.concat((pd.read_excel(f, engine="openpyxl") for f in csv_files), ignore_index=True)
            upload_result = df.to_dict('records')
            upload_result = self.clean_nan_and_nat(upload_result)
            upload_result = [
                        {k.lower(): v for k, v in d.items()}
                        for d in upload_result
                    ]
            
            for row in upload_result:
                if row['issue_date'] is not None:
                    try:
                        row['issue_date'] = datetime.strptime(row['issue_date'], '%d/%m/%Y').date()
                    except:
                        row['issue_date'] = datetime.strptime(row['issue_date'], '%Y-%m-%d').date()
                
                row['price_list_no'] = str(row['price_list_no'])
                row['block'] = str(row['block'])
                row['flat'] = str(row['flat'])
                row['floor'] = str(row['floor'])

            self.logger.info("Upload data to databse")
            self.da_user_connector.create_and_update_objects(upload_result, CptPriceListAi)
            self.logger.info("Data upload done")

            result_path = Path(self.web_data_config['copilot']['root_path'] +'\\' + str(dev_id) + '\\' + 'price_list' + '\\' + 'ai_result')
            Path(result_path).mkdir(exist_ok=True)

            for file in csv_files:
                dst = Path(result_path) / file.name
                if not dst.exists():
                    shutil.move(file, dst)

            
        
            
