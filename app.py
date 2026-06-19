import io
import re
import zipfile
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from flask import Flask, request, send_file
from flask_cors import CORS  # Harus install: pip install flask-cors

app = Flask(__name__)
CORS(app)  # Mengizinkan situs xtgem Anda mengakses backend ini

CUSTOM_CSS = """
body { font-family: sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 40px auto; padding: 0 20px; }
h1 { color: #2c3e50; border-bottom: 2px solid #3498db; }
img { max-width: 100%; height: auto; display: block; margin: 20px auto; }
.removed-link { font-style: italic; color: #555; }
"""

def sanitize_filename(name):
    name = re.sub(r'[\\/*?:"<>|]', '', name)
    return name.replace(' ', '_').lower()[:50] + ".html"

def scrape_article(url, index):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code != 200: return None
    except: return None

    soup = BeautifulSoup(res.text, 'html.parser')
    title_tag = soup.find('h1')
    title_text = title_tag.get_text().strip() if title_tag else f"Artikel_{index}"
    
    content_area = soup.find('article') or soup.find('div', class_=re.compile(r'content|entry|body', re.I)) or soup.body
    if not content_area: return None
    
    article_soup = BeautifulSoup(str(content_area), 'html.parser')
    for tag in article_soup(["script", "style", "nav", "header", "footer"]):
        tag.extract()

    for a_tag in article_soup.find_all('a'):
        text = a_tag.get_text()
        if text:
            new_tag = soup.new_tag("span")
            new_tag['class'] = 'removed-link'
            new_tag.string = text
            a_tag.replace_with(new_tag)
        else: a_tag.extract()

    for img_tag in article_soup.find_all('img'):
        src = img_tag.get('src') or img_tag.get('data-src')
        if src:
            img_tag['src'] = urljoin(url, src)
            img_tag.attrs = {'src': img_tag['src']}

    new_html = BeautifulSoup("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body></body></html>", 'html.parser')
    style_tag = new_html.new_tag("style")
    style_tag.string = CUSTOM_CSS
    new_html.head.append(style_tag)
    
    new_html.body.append(new_html.new_tag("h1"))
    new_html.body.h1.string = title_text
    new_html.body.append(article_soup)
    
    return f"{index:02d}_{sanitize_filename(title_text)}", str(new_html.prettify())

@app.route('/generate-api', methods=['POST'])
def generate_api():
    data = request.get_json()
    raw_urls = data.get('urls', '')
    urls = [url.strip() for url in raw_urls.splitlines() if url.strip()]
    
    if not urls:
        return {"error": "No URLs provided"}, 400

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for idx, url in enumerate(urls, start=1):
            result = scrape_article(url, idx)
            if result:
                filename, html_content = result
                zip_file.writestr(filename, html_content)
                
    zip_buffer.seek(0)
    return send_file(zip_buffer, mimetype='application/zip')

if __name__ == '__main__':
    app.run(debug=True)
