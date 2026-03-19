import io
from pathlib import Path

import pdfplumber
import pandas as pd
from aidial_client import Dial
from bs4 import BeautifulSoup


class DialFileContentExtractor:

    def __init__(self, endpoint: str, api_key: str):
        self.dial_client = Dial(base_url=endpoint, api_key=api_key)

    def extract_text(self, file_url: str) -> str:
        response = self.dial_client.files.download(file_url)
        filename = response.filename
        file_content: bytes = response.get_content()
        file_extension = Path(filename).suffix.lower()
        return self.__extract_text(file_content, file_extension, filename)

    def __extract_text(self, file_content: bytes, file_extension: str, filename: str) -> str:
        try:
            if file_extension == '.txt':
                return file_content.decode('utf-8', errors='ignore')

            elif file_extension == '.pdf':
                pdf_bytes = io.BytesIO(file_content)
                pages = []
                with pdfplumber.open(pdf_bytes) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            pages.append(page_text)
                return '\n\n'.join(pages)

            elif file_extension == '.csv':
                decoded = file_content.decode('utf-8', errors='ignore')
                df = pd.read_csv(io.StringIO(decoded))
                return df.to_markdown(index=False)

            elif file_extension in ['.html', '.htm']:
                decoded = file_content.decode('utf-8', errors='ignore')
                soup = BeautifulSoup(decoded, 'html.parser')
                for tag in soup(["script", "style"]):
                    tag.decompose()
                return soup.get_text(separator='\n', strip=True)

            else:
                return file_content.decode('utf-8', errors='ignore')

        except Exception as e:
            print(f"Error extracting text from {filename}: {e}")
            return ""
