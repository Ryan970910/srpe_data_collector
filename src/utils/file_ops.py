import os
import shutil

def backup_file(full_file_name):
    file_path = os.path.abspath(full_file_name)
    backuped_file = None
    if os.path.exists(full_file_name):
        for i in range(1, 100):
            backuped_file = full_file_name + f'.bk{i}'
            if not os.path.exists(backuped_file):
                shutil.move(full_file_name, backuped_file)
                return backuped_file
            
    return backuped_file            
