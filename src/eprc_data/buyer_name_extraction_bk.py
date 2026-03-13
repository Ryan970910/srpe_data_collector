import fitz  # PyMuPDF
import easyocr
import cv2
import logging
import coloredlogs
import os
import glob
import re
from .google_lens_api_call import detect_text_in_folder

PATTERN_14_DIGITS = r'\b\d{14}\b'

# Patterns to remove unwanted elements
PATTERNS_TO_REMOVE = [
    r'[A-Z][0-9]', r'BEDROOM', r'UNIT', r'^BAL$', r'https',
    r'ft[0-9]', r'[A-Z]:[0-9]', r'[0-9][A-Z]', r'^/[0-9]',
    r'^[0-9]$', r': [0-9]+', r'[0-9]+/[0-9]+/[0-9]+',
    r'呎 價', r'土地', r'資料', r'物業', r'參考', r'Average',
    r'Registry', r'property', r'etc.'
]

class EPRCBuyerNameExtraction:
    def __init__(self, buyer_info_pdf_path):
        self.buyer_info_pdf_path = buyer_info_pdf_path
        self.logger = logging.getLogger(__name__)
        coloredlogs.install(level=logging.DEBUG)
    
    def find_number_patterns(self, data_list: list, pattern: str) -> list:
        """Find all 14-digit numbers and their indices in the data list."""
        matches = []
        for index, item in enumerate(data_list):
            found = re.search(pattern, item)
            if found:
                matches.append((found.group(), index))
        return matches

    def remove_elements_with_patterns(self, input_list: list) -> list:
        """Remove elements matching specified patterns from sublists."""
        compiled_patterns = [re.compile(pattern) for pattern in PATTERNS_TO_REMOVE]
        cleaned_list_of_lists = []
        
        for sublist in input_list:
            cleaned_sublist = []
            i = 0
            while i < len(sublist):
                match_found = any(pattern.search(str(sublist[i])) for pattern in compiled_patterns)
                if match_found:
                    i += 2  # Skip next element if pattern matches
                else:
                    cleaned_sublist.append(sublist[i])
                    i += 1
            cleaned_list_of_lists.append(cleaned_sublist)
        
        return cleaned_list_of_lists

    def process_names(self, segment_list: list, results: list) -> list:
        """Process names from segments and create final result dictionary."""
        final_result_list = []
        
        for segment, (mem_no, _) in zip(segment_list, results):
            try:
                # Find line with 'ASP' or '買賣' and get subsequent names
                asp_index = next(i for i, x in enumerate(segment) if 'ASP' in x or '買賣' in x)
                names = segment[asp_index + 1:]
                
                # Clean and process names
                cleaned_names = self.remove_elements_with_patterns([names])[0]
                split_names = [item.strip() for subitem in cleaned_names 
                            for item in subitem.split(',')]
                
                # Handle Chinese character spacing
                processed_names = [
                    s.replace(' ', '') if all('\u4e00' <= c <= '\u9fff' or c == ' ' for c in s) else s 
                    for s in split_names
                ]
                
                # Create result dictionary
                final_result = {mem_no: processed_names}
                final_result_list.append(final_result)
                
            except (StopIteration, IndexError) as e:
                print(f"Error processing segment for {mem_no}: {e}")
                continue
                
        return final_result_list
    def extract_buyer_name(self):
        extraction_results = detect_text_in_folder(self.buyer_info_pdf_path)
        final_results_list = []
        for orc_text in extraction_results.items():
            results = self.find_number_patterns(orc_text[1], PATTERN_14_DIGITS)
            if not results:
                self.logger.error("No 14-digit numbers found in the data.")
                return
            
            index_list = [idx for _, idx in results]
            segment_list = [orc_text[1][start:end] for start, end in 
                   zip(index_list, index_list[1:] + [len(orc_text[1])])]
            final_results = self.process_names(segment_list, results)
            final_results_list.extend(final_results)
        return final_results_list
        
        
        
    
    