import easyocr
import cv2
import logging
import coloredlogs
import os
import glob
import traceback
import math
import re
from datetime import datetime, timedelta
from datetime import date
import pandas as pd
import numpy as np
from utils.name_guess import agg_mapping_result
from utils.email_notification import email_notification
from functools import reduce
from utils import pattern_list_locate_name_eng, pattern_list_remove_useless_word, pattern_list_remove_useless_word_final, pattern_14_digits, patterns_to_remove
from .google_lens_api_call import detect_text_in_folder
from providers.eprc_data_orm import *
from sqlalchemy import text
from itertools import chain

class EPRCBuyerNameExtraction:
    def __init__(self, buyer_info_excel_path, db_connector):
        self.buyer_info_excel_path = buyer_info_excel_path
        self.db_connector = db_connector
        self.logger = logging.getLogger(__name__)
        coloredlogs.install(level=logging.DEBUG)
        
    def find_name_pattern_indices(self,search_list):
        # Initialize a list to store the indices of matched patterns
        matched_indices = []
        name_position_list = []
        
        # Iterate over the search_list sequentially
        i = 0
        while i < len(search_list):
            # Check each pattern to see if it matches starting at the current index
            for pattern in pattern_list_locate_name_eng:
                # Convert the pattern to a list of regex patterns
                regex_patterns = [re.compile(p) for p in pattern]
                
                # Check if the remaining elements in search_list can accommodate the pattern
                if i + len(pattern) <= len(search_list):
                    # Extract a sublist of the same length as the pattern
                    sublist = search_list[i:i + len(pattern)]
                    
                    # Check if the sublist matches the regex patterns exactly
                    match = True
                    for j in range(len(pattern)):
                        if not regex_patterns[j].fullmatch(sublist[j]):
                            match = False
                            break
                    
                    # If the sublist matches the pattern exactly, record the index
                    if match:
                        matched_indices.append(i+len(pattern))
                        i += len(pattern)  # Skip ahead to avoid overlapping matches
                        break  # Move to the next index after a match is found
            else:
                # If no pattern matches, move to the next index
                i += 1
        for match_indict in matched_indices:
            start_index = match_indict
            end_index = start_index + 4
            name_position = search_list[start_index:end_index]
            name_position_list.append(name_position)
            
        return name_position_list
    
    def get_indices_before_res(self,search_list):
        # Initialize a list to store the indices
        indices = []
        
        # Iterate through the search_list
        for i in range(len(search_list)):
            # Check if the current element is 'RES'
            if search_list[i] == 'RES':
                # Append the index of the previous element
                indices.append(search_list[i - 1].replace('/',''))
        
        # Return the list of indices
        return indices
    
    def remove_elements_with_patterns_eng(self, input_list):
        # Compile the regex patterns
        compiled_patterns = [re.compile(pattern) for pattern in pattern_list_remove_useless_word]
        
        # Initialize a list to store the cleaned elements
        cleaned_list_of_lists = []
        
        for sublist in input_list:
            cleaned_sublist = []
            i = 0
            while i < len(sublist):
                match_found = False
                for pattern in compiled_patterns:
                    if pattern.search(str(sublist[i])):
                        match_found = True
                        break
                
                if match_found:
                    i += 2
                else:
                    cleaned_sublist.append(sublist[i])
                    i += 1
                    
            cleaned_list_of_lists.append(cleaned_sublist)
        
        return cleaned_list_of_lists
    
    def final_clean_name_list(self, input_list):
        compiled_patterns = [re.compile(pattern) for pattern in pattern_list_remove_useless_word_final]
    
        # Initialize result list
        cleaned_lists = []
        
        # Process each sublist
        for index, sublist in enumerate(input_list):
            # Filter out elements matching any of the patterns
            cleaned_sublist = ['|'.join(part.strip() for part in item.split('|')) for item in sublist 
                            if not any(pattern.match(item) for pattern in compiled_patterns)]

            cleaned_lists.append(cleaned_sublist)
        
        return cleaned_lists
    
    def split_and_extend_lists(self, list_of_lists):
        # Initialize the result list
        expanded_list = []
        
        # Process each sublist
        for sublist in list_of_lists:
            # Initialize a temporary list for this sublist
            temp_list = []
            
            # Process each element in the sublist
            for item in sublist:
                # Split the item by comma and strip whitespace
                item = item.replace(',', '|')
                # Extend the temporary list with all split items
                temp_list.append(item)
            
            # Add the expanded sublist to the result
            expanded_list.append(temp_list)
        
        return expanded_list
    
    def create_dict_from_lists(self, keys_list, values_list):
        # Check if lists have same length
        if len(keys_list) != len(values_list):
            raise ValueError("Lists must have the same length")
        
        # Create dictionary using dict() and zip()
        result_dict = dict(zip(keys_list, values_list))
        return result_dict
    
    def find_number_patterns(self, data_list: list, pattern: str) -> list:
        """Find all 14-digit numbers and their indices in the data list."""
        matches = []
        for index, item in enumerate(data_list):
            found = re.search(pattern, item)
            if found:
                matches.append((found.group(), index))
        return matches

    def remove_elements_with_patterns_chi(self, input_list: list) -> list:
        """Remove elements matching specified patterns from sublists."""
        compiled_patterns = [re.compile(pattern) for pattern in patterns_to_remove]
        cleaned_list_of_lists = []
        
        for sublist in input_list:
            cleaned_sublist = []
            i = 0
            while i < len(sublist):
                match_found = any(pattern.search(str(sublist[i])) for pattern in compiled_patterns)
                if match_found:
                    i += 1  # Skip next element if pattern matches
                else:
                    cleaned_sublist.append(sublist[i])
                    i += 1
            cleaned_list_of_lists.append(cleaned_sublist)
        
        return cleaned_list_of_lists
    
    def clean_nan(self, dict_list):
        return [
            {k: None if isinstance(v, float) and math.isnan(v) else v 
            for k, v in d.items()}
            for d in dict_list
        ]

    def process_names_chi(self, segment_list, results, png_path):
        """Process names from segments and create final result dictionary."""
        final_result_list = []
        
        for segment, (mem_no, _) in zip(segment_list, results):
            try:
                # Find line with 'ASP' or '買賣' and get subsequent names
                asp_index = next(i for i, x in enumerate(segment) if 'ASP' in x or '買賣' in x or '樓 契' in x or '樓' in x or '樓契' in x or '送 讓 契' in x or '轉讓' in x)
                names = segment[asp_index + 1:]
                
                # Clean and process names
                cleaned_names = self.remove_elements_with_patterns_chi([names])[0]
                
                # Handle Chinese character spacing
                processed_names = [
                    s.replace(' ', '') if all('\u4e00' <= c <= '\u9fff' or c == ' ' for c in s) else s 
                    for s in cleaned_names
                ]
                transformed_list = []
                for item in processed_names:
                    if ',' in item and bool(re.search('[\u4e00-\u9fff]', item)):
                        # Replace comma and space with pipe, remove remaining spaces
                        new_item = item.replace(', ', '|').replace(' ', '')
                        transformed_list.append(new_item)
                    elif ',' in item and not bool(re.search('[\u4e00-\u9fff]', item)):
                        new_item = item.replace(', ', '| ')
                        transformed_list.append(new_item)
                    else:
                        transformed_list.append(item)
                
                # Create result dictionary
                final_result = {mem_no: [transformed_list,png_path]}
                final_result_list.append(final_result)
                
            except (StopIteration, IndexError) as e:
                print(f"Error processing segment for {mem_no}: {e}")
                continue
                
        return final_result_list
    
    def process_names_eng(self, segment_list, results, png_path):
        """Process names from segments and create final result dictionary."""
        final_result_list = []
        
        for segment, (mem_no, _) in zip(segment_list, results):
            if mem_no == '25121800980026':
                print('hello')
            try:
                # Find line with 'ASP' or '買賣' and get subsequent names
                asp_index = next(i for i, x in enumerate(segment) if 'ASP' in x or 'CAN-ASP' in x or 'ASSGT' in x)
                names = segment[asp_index + 1:]
                
                # Clean and process names
                cleaned_names = self.remove_elements_with_patterns_chi([names])[0]
                
                # Handle Chinese character spacing
                processed_names = [
                    s.replace(' ', '') if all('\u4e00' <= c <= '\u9fff' or c == ' ' for c in s) else s 
                    for s in cleaned_names
                ]
                transformed_list = []
                for item in processed_names:
                    if ',' in item and bool(re.search('[\u4e00-\u9fff]', item)):
                        # Replace comma and space with pipe, remove remaining spaces
                        new_item = item.replace(', ', '|').replace(' ', '')
                        transformed_list.append(new_item)
                    elif ',' in item and not bool(re.search('[\u4e00-\u9fff]', item)):
                        new_item = item.replace(', ', '| ')
                        new_item = '|'.join(part.strip() for part in new_item.split('|'))
                        transformed_list.append(new_item)
                    else:
                        transformed_list.append(item)
                
                # Create result dictionary
                final_result = {mem_no: [transformed_list,png_path]}
                final_result_list.append(final_result)
                
            except (StopIteration, IndexError) as e:
                print(f"Error processing segment for {mem_no}: {e}")
                continue
                
        return final_result_list
       
    def find_partial_match(self, name_dict, row, b_or_s, original_value):
        for key in name_dict:
            if key.find(str(row['MEMONO'])) != -1:
                try:
                    if b_or_s.startswith('B'):
                        new_value = name_dict[key][0][0]
                except IndexError as error:
                    return [original_value, name_dict[key][1]]
                        
                # Extract parenthetical value from original using regex
                try:
                    original_parentheses = re.findall(r'\(((?:COMPANY|MAINLAND|LOCAL|FOREIGNER|公司|內地人|本地人|外國人))\)', row[b_or_s])
                    if b_or_s == 'BUYER ENG' and bool(re.search('[\u4e00-\u9fff]', new_value)):
                        return ['NO ENGLISH NAME PROVIDED', name_dict[key][1]]
                    
                    elif b_or_s == 'BUYER ENG' and row['BUYER ENG Google'] == 'NO ENGLISH NAME PROVIDED':
                        return ['NO ENGLISH NAME PROVIDED', name_dict[key][1]]
                    
                    elif original_parentheses:  # If there are parentheses in original
                        if '|' in new_value:
                            parts = new_value.split('|')
                            # Use the first parenthetical value for first part, second (if exists) for second part
                            new_parts = []
                            for i, part in enumerate(parts):
                                paren_value = original_parentheses[min(i, len(original_parentheses)-1)]
                                new_parts.append(f"{part.strip()} ({paren_value})")
                            return ['|'.join(new_parts), name_dict[key][1]]
                        elif '未能提供' in new_value:
                            return [original_value, name_dict[key][1]]
                        elif 'to be' in new_value.lower():
                            return ['TO BE PROVIDED']
                        else:
                            # Single value case
                            return [f"{new_value.upper()} ({original_parentheses[0]})", name_dict[key][1]]
                    elif not original_parentheses and '未能提供' in row[b_or_s]:
                        return [original_value, name_dict[key][1]]
                    elif not original_parentheses and 'to be' in new_value.lower():
                        return ['TO BE PROVIDED', name_dict[key][1]]
                    
                    return [new_value.upper(), name_dict[key][1]]  # If no parentheses in original, return as is
                except TypeError as error:
                    return [original_value, name_dict[key][1]]
                
        return original_value
    
    def find_partial_match_seller(self, name_dict, row, b_or_s, original_value):
        for key in name_dict:
            if key.find(str(row['MEMONO'])) != -1:
                try:
                    if b_or_s.startswith('S'):
                        new_value = name_dict[key][0][1]
                except IndexError as error:
                    return [original_value, name_dict[key][1]]
                        
                # Extract parenthetical value from original using regex
                try:
                    original_parentheses = re.findall(r'\((?:COMPANY|MAINLAND|LOCAL|FOREIGNER|公司|內地人|本地人|外國人)\)', row[b_or_s])
                    if b_or_s == 'SELLER ENG' and bool(re.search('[\u4e00-\u9fff]', new_value)):
                        return ['NO ENGLISH NAME PROVIDED', name_dict[key][1]]
                    
                    elif b_or_s == 'SELLER ENG' and row['SELLER ENG Google'] == 'NO ENGLISH NAME PROVIDED':
                        return ['NO ENGLISH NAME PROVIDED', name_dict[key][1]]
                    
                    elif original_parentheses:  # If there are parentheses in original
                        if '|' in new_value:
                            parts = new_value.split('|')
                            # Use the first parenthetical value for first part, second (if exists) for second part
                            new_parts = []
                            for i, part in enumerate(parts):
                                paren_value = original_parentheses[min(i, len(original_parentheses)-1)]
                                new_parts.append(f"{part.strip()} ({paren_value})")
                            return ['|'.join(new_parts), name_dict[key][1]]
                        elif '未能提供' in new_value:
                            return [original_value, name_dict[key][1]]
                        elif 'to be' in new_value.lower():
                            return ['TO BE PROVIDED']
                        else:
                            # Single value case
                            return [f"{new_value.upper()} ({original_parentheses[0]})", name_dict[key][1]]
                    elif not original_parentheses and '未能提供' in row[b_or_s]:
                        return [original_value, name_dict[key][1]]
                    elif not original_parentheses and 'to be' in new_value.lower():
                        return ['TO BE PROVIDED', name_dict[key][1]]
                    
                    return [new_value.upper(), name_dict[key][1]]  # If no parentheses in original, return as is
                except TypeError as error:
                    return [original_value, name_dict[key][1]]
                
        return original_value
        
    def extract_buyer_name_chinese(self, folder_path, historical_pngs_path, db_connector):
        # self.logger.info("Extracting buyer names from Chinese PDFs...")
        png_files = [f for f in os.listdir(folder_path) if f.endswith('.png')]
        png_files = [f for f in png_files if not f.endswith('region.png')]

        extraction_results = detect_text_in_folder(self.logger, folder_path, historical_pngs_path)
        report_data_path = glob.glob(f"{self.buyer_info_excel_path}/*.xls", recursive=True)
        report_df = pd.read_excel(report_data_path[0])
        report_df = pd.concat([pd.read_excel(file) for file in report_data_path], ignore_index=True)
        report_df['BUYER CHI Google'] = report_df['BUYER CHI']
        report_df['SELLER CHI Google'] = report_df['SELLER CHI']
        report_df[['FLOOR', 'UNIT']] = report_df[['FLOOR', 'UNIT']].fillna('NaN')
                  
        for orc_text in extraction_results.items():
            results = self.find_number_patterns(orc_text[1], pattern_14_digits)
            final_results = None
            if not results:
                self.logger.error("No 14-digit numbers found in the data.")
            else:
                index_list = [idx for _, idx in results]
                segment_list = [orc_text[1][start:end] for start, end in 
                    zip(index_list, index_list[1:] + [len(orc_text[1])])]
                final_results = self.process_names_chi(segment_list, results, orc_text[0])
                final_results = reduce(lambda x, y: {**x, **y}, final_results)
                report_df['SELLER CHI Google'] = report_df.apply(lambda row : self.find_partial_match_seller(final_results, row, 'SELLER CHI', row['SELLER CHI Google']), axis=1)
                report_df['BUYER CHI Google'] = report_df.apply(lambda row : self.find_partial_match(final_results, row, 'BUYER CHI', row['BUYER CHI Google']), axis=1)
        
        report_df['BUYER CHI Google'] = report_df['BUYER CHI Google'].apply(lambda x: x[0])
        report_df['BUYER CHI Google'] = report_df['BUYER CHI Google'].str.replace(r'\([^)]*\)', '', regex=True)
        report_df['SELLER CHI Google'] = report_df['SELLER CHI Google'].apply(lambda x: x[0])
        report_df['SELLER CHI Google'] = report_df['SELLER CHI Google'].str.replace(r'\([^)]*\)', '', regex=True)
        report_df = report_df.rename(columns={'PRICE(M)': 'PRICE_M'})

        upload_result_dict = report_df.to_dict('records')
        upload_result_dict = [
            {k.lower().replace(' ','_'): v for k, v in d.items()}
            for d in upload_result_dict
        ]
        upload_result_dict = self.clean_nan(upload_result_dict)
        date_fields = ['instrumentdate', 'delivery_date', 'export_date_time', 'land_premium_date']
        for item in upload_result_dict:
            for field in date_fields:
                if item.get(field) is not None:
                    try:
                        item[field] = datetime.strptime(item[field], '%d/%m/%Y').date()
                    except (ValueError, TypeError):
                        if field == 'land_premium_date':
                            item[field] = date(year=int(item[field]), month=1, day=1) 
                        else:
                            item[field] = item[field]
                        pass
        
        self.logger.info("Writing the updated buyer Chinese name to the report file")
        report_df.to_excel(report_data_path[0], index=False, engine='openpyxl')
        self.logger.info("Buyer Chinese name extraction completed.")
        db_connector.create_and_update_objects(upload_result_dict, EPRCBuyerData)

    def check_english_name_provided(self, origin_value, extracted_value):
        engligh_name_provided_pattern = r'^-(\s*)\((?:MAINLAND|LOCAL|COMPANY|FOREIGNER)\)(?:\|\s*-(\s*)\((?:MAINLAND|LOCAL|COMPANY|FOREIGNER)\))*$'

        try:
            if pd.isna(origin_value):
                origin_value = '-'
            if re.match(engligh_name_provided_pattern, origin_value):
                # Count the number of segments (split by '|')
                segments = origin_value.split('|')
                # Replace each segment with 'NO ENGLISH NAME PROVIDED'
                return '|'.join(['NO ENGLISH NAME PROVIDED' for _ in segments])
        except Exception as Error:
            self.logger.error(Error)
        return extracted_value
    
    # Function to detect illegal characters
    def find_illegal_chars(self, df):
        illegal_chars_found = False
        for col in df.columns:
            for idx, value in df[col].items():
                if pd.isna(value):  # Skip NaN/None values
                    continue
                text = str(value)
                # Check for control characters (ASCII 0-31, except \t, \n, \r)
                for char in text:
                    if ord(char) < 32 and char not in '\t\n\r':
                        self.logger.error(f"Illegal character found in row {idx}, column '{col}': {repr(char)} (ASCII {ord(char)})")
                        illegal_chars_found = True
        if not illegal_chars_found:
            self.logger.info("No illegal characters found in the DataFrame.")

    # Function to clean a string by removing illegal characters
    def clean_string(self, text):
        if pd.isna(text):  # Handle NaN/None
            return text
        text = str(text)
        # Remove control characters (ASCII 0-31, except \t, \n, \r)
        return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F]', '', text)

    # Function to clean the entire DataFrame
    def clean_dataframe(self, df):
        # Apply cleaning to object (string) columns
        return df.apply(lambda x: x.map(self.clean_string) if x.dtype == "object" else x)

            
    def extract_buyer_name_english(self, folder_path, historical_pngs_path, db_connector):
        png_files = [f for f in os.listdir(folder_path) if f.endswith('.png')]
        png_files = [f for f in png_files if not f.endswith('region.png') and not f.endswith('checking.png')]

        report_data_path = glob.glob(f"{self.buyer_info_excel_path}/*.xls", recursive=True)
        report_df = pd.read_excel(report_data_path[0])
        report_df = pd.concat([pd.read_excel(file) for file in report_data_path], ignore_index=True)

        report_df[['FLOOR', 'UNIT']] = report_df[['FLOOR', 'UNIT']].fillna('NaN')
        
        # datetime_cols = ['INSTRUMENTDATE', 'DELIVERY DATE', 'EXPORT DATE TIME']
        
        # for col in datetime_cols:
        #     if col in ['INSTRUMENTDATE', 'DELIVERY DATE']:
        #         report_df[col] = pd.to_datetime(report_df[col], format = '%Y-%m-%d', errors='coerce').dt.strftime('%d/%m/%Y')
        #     else:
        #         report_df[col] = pd.to_datetime(report_df[col], errors='coerce', dayfirst=True).dt.strftime('%d/%m/%Y')
        
        # report_df['DISTRICT18'] = report_df['DISTRICT18'].apply(lambda x: str(x).replace('NORTH', 'NORTHERN'))
        # report_df['BUYER ENG Google'] = report_df['BUYER ENG']
        # report_df['SELLER ENG Google'] = report_df['SELLER ENG']
        # report_df['BUYER ENG EasyOCR'] = ''
        # report_df['PNG_PATH'] = ''
            

        ### Google Vision
        # extraction_results = detect_text_in_folder(self.logger, folder_path, historical_pngs_path)

        # for orc_text in extraction_results.items():
        #     results = self.find_number_patterns(orc_text[1], pattern_14_digits)
        #     if not results:
        #         self.logger.error("No 14-digit numbers found in the data.")
        #     else:
        #         index_list = [idx for _, idx in results]
        #         segment_list = [orc_text[1][start:end] for start, end in 
        #             zip(index_list, index_list[1:] + [len(orc_text[1])])]
        #         final_results = self.process_names_eng(segment_list, results, orc_text[0])
        #         final_results = reduce(lambda x, y: {**x, **y}, final_results)
        #         report_df['SELLER ENG Google'] = report_df.apply(lambda row : self.find_partial_match_seller(final_results, row, 'SELLER ENG', row['SELLER ENG Google']), axis=1)
        #         report_df['BUYER ENG Google'] = report_df.apply(lambda row : self.find_partial_match(final_results, row, 'BUYER ENG', row['BUYER ENG Google']), axis=1)

        # report_df['PNG_PATH'] = report_df['BUYER ENG Google'].apply(lambda x: x[1] if len(x) > 1 else None)
        # report_df['PNG_PATH'] = report_df['BUYER ENG Google'].apply(
        #     lambda x: x[1] if isinstance(x, (list, tuple, np.ndarray)) and len(x) > 1 else None
        # )
        # report_df['BUYER ENG Google'] = report_df['BUYER ENG Google'].apply(lambda x: x[0])
        # report_df['SELLER ENG Google'] = report_df['SELLER ENG Google'].apply(lambda x: x[0])
        
        # # report_df['BUYER ENG Google'] = report_df['BUYER ENG Google'].apply(lambda x: '-' if pd.isna(x) else str(x))
        # result_buyer = []
        # for idx, value in enumerate(report_df['BUYER ENG Google']):
        #     try:
        #         result_buyer.append('-' if pd.isna(value) else str(value))
        #     except Exception as e:
        #         result_buyer.append('-')  # or '-' as a default value

        # result_seller = []
        # for idx, value in enumerate(report_df['SELLER ENG Google']):
        #     try:
        #         result_seller.append('-' if pd.isna(value) else str(value))
        #     except Exception as e:
        #         result_seller.append('-')  # or '-' as a default value
        

        # report_df['BUYER ENG Google'] = result_buyer
        # report_df['SELLER ENG Google'] = result_seller

        # report_df['BUYER ENG Google'] = report_df.apply(lambda x: self.check_english_name_provided(x.get('BUYER ENG', None),
        #                                                                                            x.get('BUYER ENG Google', None)
        #                                                                                           ),
        #                                                                                           axis=1
        # )

        # report_df['SELLER ENG Google'] = report_df.apply(lambda x: self.check_english_name_provided(x.get('SELLER ENG', None),
        #                                                                                            x.get('SELLER ENG Google', None)
        #                                                                                           ),
        #                                                                                           axis=1
        # )
        # # # Easy OCR
        # for png_file in png_files:
        #     file_path = os.path.join(folder_path, png_file)
        
        #     try:
        #         self.logger.info(f"Extracting text from {file_path}...")
        #         reader = easyocr.Reader(['en'])
                
        #         results_list = []   
        #         image = cv2.imread(file_path)
        #         results = reader.readtext(image)  # Extract text from the image
        #         for (bbox, text, prob) in results:
        #             # print(f"Text: {text} (Confidence: {prob:.2f})")
        #             results_list.append(text)
                        
        #         name_position_list = self.find_name_pattern_indices(results_list)
        #         name_position_list = self.remove_elements_with_patterns_eng(name_position_list)
        #         name_position_list = self.split_and_extend_lists(name_position_list)
        #         name_position_list = self.final_clean_name_list(name_position_list)
        #         memono_position_list = self.get_indices_before_res(results_list)
        #         final_result = self.create_dict_from_lists(memono_position_list, name_position_list)
        #         final_result = {key: [value, file_path] for key, value in final_result.items()}                      
        #         ## update buyer namae in Report excel file    
        #         report_df['BUYER ENG EasyOCR'] = report_df.apply(lambda row : self.find_partial_match(final_result, row, 'BUYER ENG', row['BUYER ENG EasyOCR']), axis=1)
        #         # report_df['SELLER ENG'] = report_df.apply(lambda row : self.find_partial_match(final_result, row, 'SELLER ENG', row['SELLER ENG']), axis=1)

        #     except Exception as err:
        #         err_msg = err
        #         err_traceback = traceback.format_exc()
        
        #         self.logger.error(f'Error: {err_msg}')
        #         self.logger.error(f'Traceback: {err_traceback}')

        # report_df['BUYER ENG EasyOCR'] = report_df['BUYER ENG EasyOCR'].apply(lambda x: x[0])
        # report_df['BUYER ENG EasyOCR'] = report_df.apply(lambda x: self.check_english_name_provided(x.get('BUYER ENG', None),
        #                                                                                            x.get('BUYER ENG EasyOCR', None)
        #                                                                                           ),
        #                                                                                           axis=1
        # )
        # def safe_convert(x):
        #     try:
        #         return '-' if pd.isna(x) else str(x)
        #     except (ValueError, TypeError):
        #         return '-'

        # report_df['BUYER ENG EasyOCR'] = report_df['BUYER ENG EasyOCR'].apply(safe_convert)
        # report_df['BUYER ENG EasyOCR'] = report_df['BUYER ENG EasyOCR'].apply(lambda x: '-' if pd.isna(x) else str(x))
        self.logger.info("Writing the updated buyer English name to the report file")
        # report_df['match'] = np.where(report_df['BUYER ENG Google'] == report_df['BUYER ENG EasyOCR'], 'Y', '')
        # report_df['BUYER ENG EasyOCR'] = np.where(
        #     report_df['match'] == 'Y',
        #     report_df['BUYER ENG EasyOCR'].str.replace(r'\([^)]*\)', '', regex=True),
        #     report_df['BUYER ENG EasyOCR']
        # )
        # report_df['BUYER ENG Google'] = np.where(
        #     report_df['match'] == 'Y',
        #     report_df['BUYER ENG Google'].str.replace(r'\([^)]*\)', '', regex=True),
        #     report_df['BUYER ENG Google']
        # )
        # report_df['BUYER ENG Google'] = report_df['BUYER ENG Google'].str.replace(r'\([^)]*\)', '', regex=True)
        # report_df['BUYER CHI'] = report_df['BUYER CHI'].str.replace(r'\([^)]*\)', '', regex=True)
        # # report_df = agg_mapping_result(report_df)
        # report_df = report_df.rename(columns={'PRICE(M)': 'PRICE_M'})
        # report_df['g_e_50m'] = np.where(report_df['PRICE_M'] >= 50.0, 'Y', '')
        upload_result_dict = report_df.to_dict('records')
        upload_result_dict = [
            {k.lower().replace(' ','_'): v for k, v in d.items()}
            for d in upload_result_dict
        ]
        upload_result_dict = self.clean_nan(upload_result_dict)
        upload_result_dict = [
            {k: v if v is not None else 'NaN' if k in ['floor', 'unit'] else v
            for k, v in d.items()}
            for d in upload_result_dict
        ]
        date_fields = ['instrumentdate', 'delivery_date', 'export_date_time', 'land_premium_date']
        for item in upload_result_dict:
            for field in date_fields:
                if item.get(field) is not None:
                    try:
                        item[field] = datetime.strptime(item[field], '%d/%m/%Y').date()
                    except (ValueError, TypeError):
                        if field == 'land_premium_date':
                            item[field] = date(year=int(item[field]), month=1, day=1) 
                        else:
                            item[field] = item[field]
                        pass

        # self.find_illegal_chars(report_df)
        # cleaned_report_df = self.clean_dataframe(report_df)
        # cleaned_report_df.to_excel(report_data_path[0], index=False, engine='openpyxl')
        db_connector.create_and_update_objects(upload_result_dict, EPRCBuyerData)
        self.logger.info("Buyer English name extraction completed.")

    def correct_fraction(self, data_list, origin_name_value, extracted_name_value):
        # Extract values
        for data in data_list:
            # if data.get('memono', '') == 25052200710022:
            #     print('hello')
            origin = data.get(origin_name_value, '')
            name = data.get(extracted_name_value, '')
            
            def extract_numeric_suffix(text):
                if text is None:
                    return '', ''
                match = re.search(r'(\d+(?:/\d+)?)$', text)
                return match.group(1) if match else '', text.rstrip(match.group(1) if match else '') if match else text
            
            origin_suffix, origin_text = extract_numeric_suffix(origin)
            name_suffix, name_text = extract_numeric_suffix(name)
            
            # If origin has a suffix and it differs from chi's suffix, update chi
            if origin_suffix and origin_suffix != name_suffix:
                data[extracted_name_value] = name_text + origin_suffix
                      
        return data_list

    # def transform_entry(self, entry):
    #     if entry['buyer_chi']:
    #         entry['buyer_chi'] = re.sub(r'\s+', '', entry['buyer_chi'])

    #     if entry['buyer_chi_google']:
    #         entry['buyer_chi_google'] = re.sub(r'\s+', '', entry['buyer_chi_google'])

    #     if entry['buyer_chi'] and entry['buyer_chi'].startswith('|'):
    #         entry['buyer_chi'] = entry['buyer_chi'][1:]

    #     if entry['buyer_chi_google'] and entry['buyer_chi_google'].startswith('|'):
    #         entry['buyer_chi_google'] = entry['buyer_chi_google'][1:]
        
    #     if entry['seller_chi']:
    #         entry['seller_chi'] = re.sub(r'\s+', '', entry['seller_chi'])

    #     if entry['seller_chi_google']:
    #         entry['seller_chi_google'] = re.sub(r'\s+', '', entry['seller_chi_google'])

    #     if entry['seller_chi'] and entry['seller_chi'].startswith('|'):
    #         entry['seller_chi'] = entry['seller_chi'][1:]
        
    #     if entry['seller_chi_google'] and entry['seller_chi_google'].startswith('|'):
    #         entry['seller_chi_google'] = entry['seller_chi_google'][1:]
        

    #     # Safely split all parts (handle None values)
    #     eng_parts = [part.strip() for part in entry.get('buyer_eng', '').split('|')] if entry.get('buyer_eng') else []
    #     chi_parts = [part.strip() for part in entry.get('buyer_chi', '').split('|')] if entry.get('buyer_chi') else []
    #     eng_google_parts = [part.strip() for part in entry.get('buyer_eng_google', '').split('|')] if entry.get('buyer_eng_google') else []
    #     chi_google_parts = [part.strip() for part in entry.get('buyer_chi_google', '').split('|')] if entry.get('buyer_chi_google') else []

    #     eng_parts_seller = [part.strip() for part in entry.get('seller_eng', '').split('|')] if entry.get('seller_eng') else []
    #     chi_parts_seller = [part.strip() for part in entry.get('seller_chi', '').split('|')] if entry.get('seller_chi') else []
    #     eng_google_parts_seller = [part.strip() for part in entry.get('seller_eng_google', '').split('|')] if entry.get('seller_eng_google') else []
    #     chi_google_parts_seller = [part.strip() for part in entry.get('seller_chi_google', '').split('|')] if entry.get('seller_chi_google') else []

    #     result = []
    #     result_seller = []
        
    #     # Process according to English parts order
    #     for i in range(len(eng_parts)):
    #         # Process English name
    #         eng = eng_parts[i]
    #         eng_name = eng.split('(')[0].strip()
    #         # eng_type = eng.split('(')[1].replace(')', '').strip() if '(' in eng else None
    #         eng_type = re.search(r'\(([^()]+)\)$', eng).group(1).strip() if re.search(r'\(([^()]+)\)$', eng) else None
    #         # Get matching English Google name (by order)
    #         eng_google = eng_google_parts[i] if i < len(eng_google_parts) else None
            
    #         # Get corresponding Chinese names (by order)
    #         chi = chi_parts[i] if i < len(chi_parts) else None
    #         chi_name = chi.split('(')[0].strip() if chi else None
    #         chi_google = chi_google_parts[i] if i < len(chi_google_parts) else None

    #         # Process names: remove first character if not Chinese, keep entire string if Chinese
    #         if chi_google:
    #             chi_google = chi_google[1:] if not bool(re.match(r'^[\u4e00-\u9fff]', chi_google)) else chi_google

    #         # Create new dictionary
    #         new_dict = {k: v for k, v in entry.items() if k not in [
    #                                                                 'buyer_eng', 'buyer_chi', 
    #                                                                 'buyer_eng_google', 'buyer_chi_google']}
    #         new_dict.update({
    #             'buyer_eng': eng_name,
    #             'buyer_eng_google': eng_google,
    #             'buyer_chi': chi_name,
    #             'buyer_chi_google': chi_google,
    #             'name_type_eprc': eng_type
    #         })
            
    #         if eng_name or chi_name:
    #             result.append(new_dict)
        
    #     for i in range(len(eng_parts_seller)):
    #         # Process English name
    #         eng = eng_parts_seller[i]
    #         eng_name = eng.split('(')[0].strip()
    #         # eng_type = eng.split('(')[1].replace(')', '').strip() if '(' in eng else None
    #         eng_type = re.search(r'\(([^()]+)\)$', eng).group(1).strip() if re.search(r'\(([^()]+)\)$', eng) else None
    #         # Get matching English Google name (by order)
    #         eng_google = eng_google_parts_seller[i] if i < len(eng_google_parts_seller) else None
            
    #         # Get corresponding Chinese names (by order)
    #         chi = chi_parts_seller[i] if i < len(chi_parts_seller) else None
    #         chi_name = chi.split('(')[0].strip() if chi else None
    #         chi_google = chi_google_parts_seller[i] if i < len(chi_google_parts_seller) else None

    #         # Process names: remove first character if not Chinese, keep entire string if Chinese
    #         if chi_google:
    #             chi_google = chi_google[1:] if not bool(re.match(r'^[\u4e00-\u9fff]', chi_google)) else chi_google

    #         # Create new dictionary
    #         new_dict = {k: v for k, v in entry.items() if k not in [
    #                                                                 'seller_eng', 'seller_chi', 
    #                                                                 'seller_eng_google', 'seller_chi_google']}
    #         new_dict.update({
    #             'seller_eng': eng_name,
    #             'seller_eng_google': eng_google,
    #             'seller_chi': chi_name,
    #             'seller_chi_google': chi_google,
    #             'name_type_eprc_seller': eng_type
    #         })
            
    #         if eng_name or chi_name:
    #             result_seller.append(new_dict)
        
    #     # Add any remaining Chinese-only entries
    #     for i in range(len(eng_parts), len(chi_parts)):
    #         chi = chi_parts[i]
    #         chi_name = chi.split('(')[0].strip()
    #         chi_google = chi_google_parts[i] if i < len(chi_google_parts) else None
            
    #         new_dict = {k: v for k, v in entry.items() if k not in ['buyer_eng', 'buyer_chi', 'buyer_eng_google', 'buyer_chi_google']}
    #         new_dict.update({
    #             'buyer_eng': None,
    #             'buyer_eng_google': None,
    #             'buyer_chi': chi_name,
    #             'buyer_chi_google': chi_google,
    #             'name_type_ref': None
    #         })
            
    #         if chi_name:
    #             result.append(new_dict)

    #     # Add any remaining Chinese-only entries
    #     for i in range(len(eng_parts_seller), len(chi_parts_seller)):
    #         chi = chi_parts_seller[i]
    #         chi_name = chi.split('(')[0].strip()
    #         chi_google = chi_google_parts_seller[i] if i < len(chi_google_parts_seller) else None
            
    #         new_dict = {k: v for k, v in entry.items() if k not in ['seller_eng', 'seller_chi', 'seller_eng_google', 'seller_chi_google']}
    #         new_dict.update({
    #             'seller_eng': None,
    #             'seller_eng_google': None,
    #             'seller_chi': chi_name,
    #             'seller_chi_google': chi_google,
    #             'name_type_ref_seller': None
    #         })
            
    #         if chi_name:
    #             result_seller.append(new_dict)
             
    #     return [result,result_seller]

    def transform_entry(self, entry):
        # Helper function to clean Chinese fields
        def clean_chinese_field(value):
            if value:
                value = re.sub(r'\s+', '', value)
                if value.startswith('|'):
                    value = value[1:]
            return value
        
        # Clean Chinese fields
        for field in ['buyer_chi', 'buyer_chi_google', 'seller_chi', 'seller_chi_google']:
            if field in entry:
                entry[field] = clean_chinese_field(entry[field])
        
        # Helper function to split fields safely
        def split_field(value):
            return [part.strip() for part in value.split('|')] if value else []
        
        # Split all fields into parts
        buyer_fields = {
            'eng': split_field(entry.get('buyer_eng')),
            'chi': split_field(entry.get('buyer_chi')),
            'eng_google': split_field(entry.get('buyer_eng_google')),
            'chi_google': split_field(entry.get('buyer_chi_google'))
        }
        
        seller_fields = {
            'eng': split_field(entry.get('seller_eng')),
            'chi': split_field(entry.get('seller_chi')),
            'eng_google': split_field(entry.get('seller_eng_google')),
            'chi_google': split_field(entry.get('seller_chi_google'))
        }
        
        # Helper function to process a role (buyer or seller)
        def process_role(field_parts, role_prefix):
            results = []
            eng_parts = field_parts['eng']
            chi_parts = field_parts['chi']
            eng_google_parts = field_parts['eng_google']
            chi_google_parts = field_parts['chi_google']
            
            # Process English-primary entries
            for i in range(len(eng_parts)):
                eng = eng_parts[i]
                # eng_name = eng.split('(')[0].strip()
                eng_name = eng[:eng.rfind('(')].strip() if '(' in eng else eng.strip()
                eng_type = re.search(r'\(([^()]+)\)$', eng).group(1).strip() if re.search(r'\(([^()]+)\)$', eng) else None
                eng_google = eng_google_parts[i] if i < len(eng_google_parts) else None
                
                chi = chi_parts[i] if i < len(chi_parts) else None
                chi_name = chi.split('(')[0].strip() if chi else None
                chi_google = chi_google_parts[i] if i < len(chi_google_parts) else None
                
                # Clean Google Chinese name if not starting with Chinese character
                if chi_google and not re.match(r'^[\u4e00-\u9fff]', chi_google):
                    chi_google = chi_google[1:]
                
                # Create new dictionary for this entry
                excluded_keys = [
                    f'{role_prefix}_eng', f'{role_prefix}_chi',
                    f'{role_prefix}_eng_google', f'{role_prefix}_chi_google'
                ]
                
                new_dict = {k: v for k, v in entry.items() if k not in excluded_keys}
                
                # Determine type field name based on role
                type_field = 'name_type_eprc' if role_prefix == 'buyer' else 'name_type_eprc_seller'
                
                new_dict.update({
                    f'{role_prefix}_eng': eng_name,
                    f'{role_prefix}_eng_google': eng_google,
                    f'{role_prefix}_chi': chi_name,
                    f'{role_prefix}_chi_google': chi_google,
                    type_field: eng_type
                })
                
                if eng_name or chi_name:
                    results.append(new_dict)
            
            # Process Chinese-only entries (remaining after English parts)
            for i in range(len(eng_parts), len(chi_parts)):
                chi = chi_parts[i]
                # chi_name = chi.split('(')[0].strip()
                chi_name = chi[:chi.rfind('(')].strip() if '(' in chi else chi.strip()
                chi_google = chi_google_parts[i] if i < len(chi_google_parts) else None
                
                # Create new dictionary for this entry
                excluded_keys = [
                    f'{role_prefix}_eng', f'{role_prefix}_chi',
                    f'{role_prefix}_eng_google', f'{role_prefix}_chi_google'
                ]
                
                new_dict = {k: v for k, v in entry.items() if k not in excluded_keys}
                
                # Determine type field name based on role
                type_field = 'name_type_ref' if role_prefix == 'buyer' else 'name_type_ref_seller'
                
                new_dict.update({
                    f'{role_prefix}_eng': None,
                    f'{role_prefix}_eng_google': None,
                    f'{role_prefix}_chi': chi_name,
                    f'{role_prefix}_chi_google': chi_google,
                    type_field: None
                })
                
                if chi_name:
                    results.append(new_dict)
            
            return results
        
        # Process both buyer and seller
        buyer_results = process_role(buyer_fields, 'buyer')
        seller_results = process_role(seller_fields, 'seller')

        try:
            # return_result = [entry.copy()]
            # return_result[0].update({
            #     'seller_eng': seller_results[0].get('seller_eng') if seller_results else None,
            #     'seller_eng_google': seller_results[0].get('seller_eng_google') if seller_results else None,
            #     'seller_chi': seller_results[0].get('seller_chi') if seller_results else None,
            #     'seller_chi_google': seller_results[0].get('seller_chi_google') if seller_results else None,
            #     'name_type_eprc_seller': seller_results[0].get('name_type_eprc_seller') if seller_results else None,

            #     'buyer_eng': buyer_results[0].get('buyer_eng') if buyer_results else None,
            #     'buyer_eng_google': buyer_results[0].get('buyer_eng_google') if buyer_results else None,
            #     'buyer_chi': buyer_results[0].get('buyer_chi') if buyer_results else None,
            #     'buyer_chi_google': buyer_results[0].get('buyer_chi_google') if buyer_results else None,
            #     'name_type_eprc': buyer_results[0].get('name_type_eprc') if buyer_results else None
            # })
            buyer_return_result = []
            seller_return_result = []
            if buyer_results:
                buyer_return_result.extend(buyer_results)
            if seller_results:
                seller_return_result.extend(seller_results)

        except (IndexError, KeyError):
            pass

        # if buyer_results:
        #     return_result = buyer_results
        # elif seller_results:
        #     return_result = seller_results
        # else:
        #     return_result = entry

        return [{"buyer_result": buyer_return_result}, 
                {"seller_result": seller_return_result}]
    
    def transform_dict(self, original_dict):
        # Process English names
        buyer_eng = original_dict.get('buyer_eng')
        buyer_eng_google = original_dict.get('buyer_eng_google', '')
        
        if buyer_eng is not None:
            eng_initials = ''.join([part[0] for part in buyer_eng.split()])
            eng_names = [name.strip() for name in buyer_eng_google.split('|') if name.strip()]
            
            matching_eng_name = None
            for name in eng_names:
                name_initials = ''.join([part[0] for part in name.split()])
                if name_initials == eng_initials:
                    matching_eng_name = name
                    break
            
            if matching_eng_name:
                original_dict['buyer_eng_google'] = matching_eng_name
        
        # Process Chinese names (same logic, but no splitting needed if it's a single string)
        buyer_chi = original_dict.get('buyer_chi')
        buyer_chi_google = original_dict.get('buyer_chi_google', '')
        
        if buyer_chi is not None and buyer_chi_google is not None:
            chi_initials = ''.join([char[0] for char in buyer_chi])  # e.g., "張三" → "張三" (or modify if needed)
            chi_names = [name.strip() for name in buyer_chi_google.split('|') if name.strip()]
            
            matching_chi_name = None
            for name in chi_names:
                name_initials = name[0]  # Assumes first character is surname (modify if needed)
                if name_initials == chi_initials[0]:  # Compare first character only (adjust logic if needed)
                    matching_chi_name = name
                    break
            
            if matching_chi_name:
                original_dict['buyer_chi_google'] = matching_chi_name
        
        return original_dict  # Return the modified dictionary

    def name_guess_each_buyer(self, db_connector, email_config):
        ocr_data_query = f"""SELECT *
                             FROM eprc_buyer_data"""
        
        with db_connector.engine.connect() as connection:
            rs = connection.execute(text(ocr_data_query))
            rs_dict = rs.mappings().all()
        
        res_dict = []
        for obj in rs_dict:
            res_dict.append(dict(obj))
        
        # # Process the list
        result_list = []
        # for record in res_dict:
        #     if record['buyer_eng'] and "|" in record['buyer_eng']:
        #         # Split names and create new records
        #         names = [name.strip() for name in record['buyer_eng'].split("|")]
        #         for name in names:
        #             new_record = record.copy()
        #             new_record['buyer_eng'] = name
        #             result_list.append(new_record)
        #     else:
        #         # Keep original record if no pipe character
        #         result_list.append(record.copy())

        for entry in res_dict:
            result_list.extend(self.transform_entry(entry))
            # result_list.extend(self.transform_entry(entry)) if isinstance(self.transform_entry(entry), list) else result_list.append(self.transform_entry(entry))

        # for index, entry in enumerate(result_list):
        #     no_name_pattern = r'^-(\s*)\((?:MAINLAND|LOCAL|COMPANY|FOREIGNER)\)'
        #     if entry['buyer_chi'] is None or entry['buyer_chi'] == '-':
        #         entry['buyer_chi'] = '未能提供中文名稱'
        #         entry['buyer_chi_google'] = '未能提供中文名稱'
            
        #     if entry['buyer_eng'] is None or entry['buyer_eng'] == '-':
        #         entry['buyer_eng'] = 'NO ENGLISH NAME PROVIDED'
        #         entry['buyer_eng_google'] = 'NO ENGLISH NAME PROVIDED'

        #     if entry['buyer_chi'].startswith('未'):
        #         entry['buyer_chi_google'] = '未能提供中文名稱'
            
        #     if entry['buyer_eng'] == 'NO ENGLISH NAME PROVIDED':
        #         entry['buyer_eng_google'] = 'NO ENGLISH NAME PROVIDED'
                
        #     if re.match(no_name_pattern, entry['buyer_chi']):
        #         entry['buyer_chi_google'] = '未能提供中文名稱'
    
        #     if re.match(no_name_pattern, entry['buyer_eng']):
        #         entry['buyer_eng_google'] = 'NO ENGLISH NAME PROVIDED'

        #     if entry['seller_chi'] is None or entry['seller_chi'] == '-':
        #         entry['seller_chi'] = '未能提供中文名稱'
        #         entry['seller_chi_google'] = '未能提供中文名稱'
            
        #     if entry['seller_eng'] is None or entry['seller_eng'] == '-':
        #         entry['seller_eng'] = 'NO ENGLISH NAME PROVIDED'
        #         entry['seller_eng_google'] = 'NO ENGLISH NAME PROVIDED'

        #     if entry['seller_chi'].startswith('未'):
        #         entry['seller_chi_google'] = '未能提供中文名稱'
            
        #     if entry['seller_eng'] == 'NO ENGLISH NAME PROVIDED':
        #         entry['seller_eng_google'] = 'NO ENGLISH NAME PROVIDED'
                
        #     if re.match(no_name_pattern, entry['seller_chi']):
        #         entry['seller_chi_google'] = '未能提供中文名稱'
    
        #     if re.match(no_name_pattern, entry['seller_eng']):
        #         entry['seller_eng_google'] = 'NO ENGLISH NAME PROVIDED'
        #     result_list[index] = entry

        buyer_result_list = [d for d in result_list if 'buyer_result' in d]
        seller_result_list = [d for d in result_list if 'seller_result' in d]

        buyer_result_list = list(chain.from_iterable(d.values() for d in buyer_result_list))
        seller_result_list = list(chain.from_iterable(d.values() for d in seller_result_list))

        buyer_result_list = [item for sublist in buyer_result_list for item in sublist if isinstance(item, dict)]
        seller_result_list = [item for sublist in seller_result_list for item in sublist if isinstance(item, dict)]

        for entry in buyer_result_list:
            no_name_pattern = r'^-(\s*)\((?:MAINLAND|LOCAL|COMPANY|FOREIGNER|公司|內地人|本地人|外國人)\)'
            
            # Define helper for repetitive logic
            def process_name(prefix):
                chi_key = f'{prefix}_chi'
                eng_key = f'{prefix}_eng'
                
                # Chinese name
                chi_val = entry.get(chi_key)
                
                if chi_val in (None, '-') or re.match(no_name_pattern, chi_val):
                    entry[chi_key] = '未能提供中文名稱'
                    entry[f'{chi_key}_google'] = '未能提供中文名稱'
                elif chi_val.startswith('未'):
                    entry[f'{chi_key}_google'] = '未能提供中文名稱'
                
                # English name  
                eng_val = entry.get(eng_key)
                if eng_val in (None, '-') or re.match(no_name_pattern, eng_val):
                    entry[eng_key] = 'NO ENGLISH NAME PROVIDED'
                    entry[f'{eng_key}_google'] = 'NO ENGLISH NAME PROVIDED'
                elif eng_val == 'NO ENGLISH NAME PROVIDED':
                    entry[f'{eng_key}_google'] = 'NO ENGLISH NAME PROVIDED'
            
            # Process both buyer and seller
            process_name('buyer')

        for entry in seller_result_list:
            no_name_pattern = r'^-(\s*)\((?:MAINLAND|LOCAL|COMPANY|FOREIGNER|公司|內地人|本地人|外國人)\)'
            
            # Define helper for repetitive logic
            def process_name(prefix):
                chi_key = f'{prefix}_chi'
                eng_key = f'{prefix}_eng'
                
                # Chinese name
                chi_val = entry.get(chi_key)
                
                if chi_val in (None, '-') or re.match(no_name_pattern, chi_val):
                    entry[chi_key] = '未能提供中文名稱'
                    entry[f'{chi_key}_google'] = '未能提供中文名稱'
                elif chi_val.startswith('未'):
                    entry[f'{chi_key}_google'] = '未能提供中文名稱'
                
                # English name  
                eng_val = entry.get(eng_key)
                if eng_val in (None, '-') or re.match(no_name_pattern, eng_val):
                    entry[eng_key] = 'NO ENGLISH NAME PROVIDED'
                    entry[f'{eng_key}_google'] = 'NO ENGLISH NAME PROVIDED'
                elif eng_val == 'NO ENGLISH NAME PROVIDED':
                    entry[f'{eng_key}_google'] = 'NO ENGLISH NAME PROVIDED'
            
            # Process both buyer and seller
            process_name('seller')


        buyer_result_list = self.correct_fraction(buyer_result_list, 'buyer_chi', 'buyer_chi_google')
        buyer_result_list = self.correct_fraction(buyer_result_list, 'buyer_eng', 'buyer_eng_google')

        seller_result_list = self.correct_fraction(seller_result_list, 'seller_chi', 'seller_chi_google')
        seller_result_list = self.correct_fraction(seller_result_list, 'seller_eng', 'seller_eng_google')

        # result_list = [self.transform_dict(d) for d in result_list]

        # name_list_dict = [{'memono':d['memono'], 'BUYER ENG Google': d['buyer_eng_google']} for d in result_list]
        # name_list_df = pd.DataFrame(name_list_dict)
        # name_list_df = agg_mapping_result(name_list_df)
        # name_list_df.rename(columns={'BUYER ENG Google':'buyer_eng'}, inplace=True)
        # upload_result_dict = name_list_df.to_dict('records')
        # for index, item in enumerate(upload_result_dict):
        #     item['record_id'] = index
        # db_connector.create_and_update_objects(upload_result_dict, EPRCBuyerNameGuessData)
            
        name_type_replacement_rules = {
            'MAINLAND': 'M',
            'LOCAL': 'H',
            'COMPANY': 'C',
            'FOREIGNER': 'F',
            'UNCLASSIFIED': 'U'
        }

        # results = []

        # for entry in res_dict:
        #     # Get all non-name keys to copy to each result
        #     base_data = {k: v for k, v in entry.items() 
        #                 if k not in ['buyer_eng', 'buyer_eng_google', 
        #                             'buyer_chi', 'buyer_chi_google']}
            
        #     # Split all name fields
        #     if entry['buyer_eng']:
        #         masked_en = [x.strip() for x in entry['buyer_eng'].split('|')]
        #     if entry['buyer_eng_google']:
        #         unmasked_en = [x.strip() for x in entry['buyer_eng_google'].split('|')]
        #     if entry['buyer_chi']:
        #         masked_chi = [x.strip() for x in entry['buyer_chi'].split('|')]
        #     if entry['buyer_chi_google']:
        #         unmasked_chi = [x.strip() for x in entry['buyer_chi_google'].split('|')]
            
        #     # Create initials mapping for English names
        #     unmasked_en_map = {}
        #     is_company = False
        #     for name in unmasked_en:
        #         if 'COMPANY' not in name:
        #             parts = name.split()
        #             initials = ' '.join([part[0] for part in parts])
        #             unmasked_en_map[initials] = name
        #         else:
        #             unmasked_en_map[name] = name
        #             is_company = True
            
        #     # Process each masked name pair (English and Chinese)
        #     for i, (masked_name_en, masked_name_chi) in enumerate(zip(masked_en, masked_chi)):
        #         # Process English name
        #         if '(' in masked_name_en:
        #             name_part, type_part = masked_name_en.rsplit('(', 1)
        #             clean_name_en = name_part.strip()
        #             name_type = type_part.replace(')', '').strip()
        #         else:
        #             clean_name_en = masked_name_en.strip()
        #             name_type = None
                
        #         # Process Chinese name (keep the same type as English)
        #         if '(' in masked_name_chi:
        #             name_part_chi = masked_name_chi.split('(')[0].strip()
        #         else:
        #             name_part_chi = masked_name_chi.strip()

        #          # Create result dictionary
        #         result_dict = base_data.copy()
                
        #         # Get initials for matching
        #         if not is_company:
        #             parts = clean_name_en.split()
        #             initials = ' '.join([part[0] for part in parts])
        #             result_dict.update({
        #             'buyer_eng_origin': clean_name_en,
        #             'buyer_chi_origin': name_part_chi,
        #             'buyer_eng_google': unmasked_en_map.get(initials),
        #             'buyer_chi_google': unmasked_chi[i] if i < len(unmasked_chi) else None,
        #             'name_type_ref': name_type
        #             })
        #         elif is_company or unmasked_en_map.get(initials):
        #             initials = name
        #             result_dict.update({
        #             'buyer_eng_origin': clean_name_en,
        #             'buyer_chi_origin': name_part_chi,
        #             'buyer_eng_google': name,
        #             'buyer_chi_google': unmasked_chi[i] if i < len(unmasked_chi) else None,
        #             'name_type_ref': name_type
        #             })
                
                
        #         if 'X' not in result_dict['buyer_chi_origin']:
        #             result_dict['buyer_chi_google'] = result_dict['buyer_chi_origin']

        #         results.append(result_dict)
        
        buyer_name_guess_input_df = pd.DataFrame(buyer_result_list)
        buyer_name_guess_input_df = agg_mapping_result(buyer_name_guess_input_df, 'Buyer')
        buyer_name_guess_result = buyer_name_guess_input_df.to_dict('records')

        seller_name_guess_input_df = pd.DataFrame(seller_result_list)
        seller_name_guess_input_df = agg_mapping_result(seller_name_guess_input_df, 'Seller')
        seller_name_guess_result = seller_name_guess_input_df.to_dict('records')

        for item in buyer_name_guess_result:
            if 'name_type_eprc' in item and item['name_type_eprc'] in name_type_replacement_rules:
                item['name_type_eprc'] = name_type_replacement_rules[item['name_type_eprc']]

        for item in seller_name_guess_result:
            if 'name_type_eprc_seller' in item and item['name_type_eprc_seller'] in name_type_replacement_rules:
                item['name_type_eprc_seller'] = name_type_replacement_rules[item['name_type_eprc_seller']]

        for index, item in enumerate(buyer_name_guess_result):
            item['record_id'] = index
        
        for index, item in enumerate(seller_name_guess_result):
            item['record_id'] = index

        keys_to_keep_buyer = {'record_id', 'memono', 'buyer_eng', 'buyer_eng_google', 
                        'buyer_chi', 'buyer_chi_google', 'name_type_eprc', 'name_type'}  # Specify what to keep instead

        keys_to_keep_seller = {'record_id', 'memono', 'name_type_eprc_seller', 'name_type_seller',
                        'seller_eng', 'seller_eng_google', 'seller_chi', 'seller_chi_google'}
        
        buyer_results = [
            dict(filter(lambda item: item[0] in keys_to_keep_buyer, d.items()))
            for d in buyer_name_guess_result
        ]

        seller_results = [
            dict(filter(lambda item: item[0] in keys_to_keep_seller, d.items()))
            for d in seller_name_guess_result
        ]

        keys_to_rename = {
            'buyer_eng': 'buyer_eng_origin',
            'buyer_eng_google': 'buyer_eng', 
            'buyer_chi': 'buyer_chi_origin',
            'buyer_chi_google': 'buyer_chi',
            'seller_eng': 'seller_eng_origin',
            'seller_eng_google': 'seller_eng',
            'seller_chi': 'seller_chi_origin',
            'seller_chi_google': 'seller_chi'}

        buyer_results = [
            {keys_to_rename.get(k,k): v for k, v in d.items()}
             for d in buyer_results
        ]

        seller_results = [
            {keys_to_rename.get(k,k): v for k, v in d.items()}
             for d in seller_results
        ]

        def drop_duplicates_dicts(dict_list, subset_keys):
            seen = set()
            unique_dicts = []
            
            for d in dict_list:
                key_tuple = tuple(d.get(key, None) for key in subset_keys)
            
                if key_tuple not in seen:
                    seen.add(key_tuple)
                    unique_dicts.append(d)
        
            return unique_dicts
        
        buyer_results = drop_duplicates_dicts(buyer_results, ['memono', 'buyer_eng', 'buyer_chi', 
                                                  'buyer_eng_origin', 'buyer_chi_origin'])
        
        seller_results = drop_duplicates_dicts(seller_results, ['memono', 'seller_eng', 'seller_chi',
                                                  'seller_eng_origin', 'seller_chi_origin'])

        db_connector.create_and_update_objects(buyer_results, EPRCBuyerNameGuessData)
        db_connector.create_and_update_objects(seller_results, EPRCSellerNameGuessData)

        today = datetime.now().date()
        days_since_monday = today.weekday()
        monday = today - timedelta(days=days_since_monday)
        start_date = (monday - timedelta(days=10)).strftime("%d/%m/%Y")
        end_date = (monday - timedelta(days=4)).strftime("%d/%m/%Y")
        email_content = f"""<!DOCTYPE html>
                            <html>
                            <body>
                            <p>Dear All,</p>
                            <p>The <b>EPRC_BUYER/SELLER_NAME_GUESS</b> table has been updated with data for the delivery date range from <b>{start_date}</b> to <b>{end_date}</b>.</p>
                            <br>
                            <p>Best regards,</p>
                            <p>PIP Team</p>
                            </body>
                            </html>
                        """  
        email_config = email_config['email_config']
        send_email = email_notification(email_config, 'EPRC Buyer/Seller Name Guess Job', email_content)

        
                
        
        
                
    
    