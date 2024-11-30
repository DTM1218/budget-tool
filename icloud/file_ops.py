import os
import shutil
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Union, Tuple

from numbers_parser import Document

from pyicloud import PyiCloudService
from pyicloud.services.drive import DriveNode

numbers_file_name = 'budget.numbers'


def get_numbers_file(service: PyiCloudService) -> Tuple[Document, str]:
    num_file: Union[DriveNode, None] = None
    # This should fail only if the file doesn't exist
    try:
        latest_modified = datetime.fromtimestamp(os.path.getmtime(numbers_file_name)) + timedelta(hours=8)
    except FileNotFoundError:
        latest_modified = None
    now = datetime.utcnow()

    for file_name in service.drive.root['Desktop'].dir():
        if 'budget' in file_name.lower():
            temp = service.drive.root['Desktop'][file_name]
            modified = temp.date_modified
            # Edge case for 12AM files "from the future" (date_modified holds 12-hour values)
            if modified > now:
                modified = modified - timedelta(hours=12)
            if latest_modified is None or modified > latest_modified:
                num_file = temp
                latest_modified = modified

    if not num_file:
        print('Budget file is up to date, returning data.')
    else:
        print('Newer Budget file found! Collecting data...')
        with num_file.open(stream=True) as response:
            zip_file_name = num_file.name + '.zip'
            extract_path = 'temp'
            zip_contents = Path(extract_path + "/" + num_file.name)
            with open(zip_file_name, 'wb') as file_out:
                print('Data retrieved!  Writing to zip file...')
                file_out.write(response.content)
            with zipfile.ZipFile(zip_file_name, 'r') as zip_file:
                print('Extracting zip contents...')
                zip_file.extractall(extract_path)
            print('Deleting zip file...')
            os.remove(zip_file_name)
            print('Compiling uncompressed contents...')
            shutil.make_archive(num_file.name, 'zip', extract_path)
            shutil.move(zip_file_name, numbers_file_name)
            print('Deleting temp zip folder...')
            shutil.rmtree(extract_path)
        print(f'Updated file saved as {numbers_file_name}, returning data.')
    return Document(numbers_file_name), numbers_file_name
