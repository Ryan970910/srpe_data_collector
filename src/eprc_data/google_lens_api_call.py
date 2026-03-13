import os
import json
from google.cloud import vision
from google.oauth2 import service_account
import traceback
import tempfile
import re
import io



def detect_text_in_folder(logger, folder_path, historical_pngs_path):
    # # Read VISION_KEY content from environment
    # vision_key_content = os.environ.get('VISION_KEY')
    # with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as temp_file:
    #     temp_file.write(vision_key_content)
    #     temp_file_path = temp_file.name

    temp_file_path = r'C:\Users\ryanchen\Desktop\VISION_KEY.json'

    # # Use the file path
    client = vision.ImageAnnotatorClient.from_service_account_file(temp_file_path)

    # os.unlink(temp_file_path)
    
    if os.path.isfile(folder_path):
        png_files = [folder_path]
    elif os.path.isdir(folder_path):
        # Get a list of all PNG files in the folder
        png_files = [f for f in os.listdir(folder_path) if f.endswith('.png')]
        png_files = [f for f in png_files if not f.endswith('region.png') and not f.endswith('checking.png')]
    # Dictionary to store OCR results for each file
    ocr_results = {}
    
    if historical_pngs_path is not None:
        with open(historical_pngs_path, "r") as file:
            historical_extraction_data = json.load(file)

    # Loop through each PNG file
    for png_file in png_files:
        file_path = os.path.join(folder_path, png_file)
        if historical_pngs_path is not None and file_path not in historical_extraction_data:
            try:
                logger.info(f"Extracting text from {file_path}")
                with io.open(file_path, 'rb') as image_file:
                    content = image_file.read()
                
                image = vision.Image(content=content)
                response = client.text_detection(image=image)          
                word_blocks = response.text_annotations[1:]
                
                # Group words by approximate Y-coordinate (horizontal line)
                line_groups = {}
                tolerance = 5  # Adjust this tolerance (in pixels) based on your image
                ocr_text = []
                for word in word_blocks:
                    # Get the average Y-coordinate of the bounding box
                    vertices = word.bounding_poly.vertices
                    y_coords = [vertex.y for vertex in vertices]
                    avg_y = sum(y_coords) / len(y_coords)

                    # Find or create a group for this Y-coordinate
                    assigned = False
                    for line_y in line_groups:
                        if abs(line_y - avg_y) <= tolerance:
                            line_groups[line_y].append(word)
                            assigned = True
                            break
                    if not assigned:
                        line_groups[avg_y] = [word]

                # Sort words in each line by X-coordinate and reconstruct the text
                for line_y in sorted(line_groups.keys()):
                    # Sort words left-to-right based on the leftmost X-coordinate
                    words = sorted(line_groups[line_y], key=lambda w: w.bounding_poly.vertices[0].x)
                    line_text = " ".join(word.description for word in words)
                    ocr_text.append(line_text)
                    
                ocr_results[file_path] = ocr_text
                try:
                    with open(historical_pngs_path, 'r') as file:
                        existing_data = json.load(file)
                except FileNotFoundError:
                    existing_data = {}
                existing_data.update(ocr_results)
                existing_data = ocr_results
                with open(historical_pngs_path, 'w') as file:
                    json.dump(existing_data, file, indent=4)

            except Exception as err:
                err_msg = err
                err_traceback = traceback.format_exc()
        
                logger.error(f'Error: {err_msg}')
                logger.error(f'Traceback: {err_traceback}')
        
        elif historical_pngs_path is None:          
            try:
                logger.info(f"Extracting text from {file_path}")
                with io.open(folder_path, 'rb') as image_file:
                    content = image_file.read()
                
                image = vision.Image(content=content)
                response = client.text_detection(image=image)          
                word_blocks = response.text_annotations[1:]
                
                # Group words by approximate Y-coordinate (horizontal line)
                line_groups = {}
                tolerance = 5  # Adjust this tolerance (in pixels) based on your image
                ocr_text = []
                for word in word_blocks:
                    # Get the average Y-coordinate of the bounding box
                    vertices = word.bounding_poly.vertices
                    y_coords = [vertex.y for vertex in vertices]
                    avg_y = sum(y_coords) / len(y_coords)

                    # Find or create a group for this Y-coordinate
                    assigned = False
                    for line_y in line_groups:
                        if abs(line_y - avg_y) <= tolerance:
                            line_groups[line_y].append(word)
                            assigned = True
                            break
                    if not assigned:
                        line_groups[avg_y] = [word]

                # Sort words in each line by X-coordinate and reconstruct the text
                for line_y in sorted(line_groups.keys()):
                    # Sort words left-to-right based on the leftmost X-coordinate
                    words = sorted(line_groups[line_y], key=lambda w: w.bounding_poly.vertices[0].x)
                    line_text = " ".join(word.description for word in words)
                    ocr_text.append(line_text)
                    
                ocr_results[file_path] = ocr_text
            
            except Exception as err:
                err_msg = err
                err_traceback = traceback.format_exc()
        
                logger.error(f'Error: {err_msg}')
                logger.error(f'Traceback: {err_traceback}')

        else:
            logger.info(f"Skipping {png_file} as it has already been processed.")
            ocr_results[file_path] = historical_extraction_data[file_path]

    return ocr_results

