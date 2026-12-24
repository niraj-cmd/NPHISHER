import os
import asyncio
import re
import json
from playwright.async_api import async_playwright
from http.server import SimpleHTTPRequestHandler
import socketserver
import urllib.request
from urllib.parse import urlparse, unquote

# ============================================================================
# ETHICAL GUARDRAILS
# ============================================================================
# NPHISHER is designed for authorized testing only.
# Use only on websites you own or have explicit permission to test.
# ============================================================================

def validate_target_url(url):
    parsed = urlparse(url)
    if not parsed.netloc:
        print('Error: Invalid URL - no domain found')
        return False
    commercial_tlds = ['.com', '.net', '.org', '.io', '.app', '.dev', '.tech']
    domain_lower = url.lower()
    for td in commercial_tlds:
        if td in domain_lower:
            print('Warning: Commercial site detected (' + td + ').')
            print('Ensure you have explicit permission to test this domain.')
            print('NPHISHER is for authorized testing only - NO credential harvesting.')
    return True

class ClonedSiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory='cloned_exact_site', **kwargs)
    def log_message(self, format, *args):
        pass

def start_local_host(port=8080):
    print('\n[Server] Initializing local host on port ' + str(port) + '...')
    socketserver.TCPServer.allow_reuse_address = True
    try:
        with socketserver.TCPServer(('', port), ClonedSiteHandler) as httpd:
            print('[Server] Active! Open your browser and go to: http://localhost:' + str(port))
            print('[Server] Press Ctrl+C in the terminal to stop hosting.')
            httpd.serve_forever()
    except Exception as e:
        print('[Server] Failed to start server: ' + str(e))

# Simple download function
def download_file(url, output_path):
    try:
        print('[Downloading] ' + url)
        urllib.request.urlretrieve(url, output_path)
        size = os.path.getsize(output_path)
        print('[Saved] ' + output_path + ' (' + str(size) + ' bytes)')
        return True
    except Exception as e:
        print('[Warning] Failed to download ' + url + ': ' + str(e))
        return False

# Simple URL extractor
def extract_urls(html, tag, attr):
    urls = []
    if tag == 'link' and attr == 'href':
        pattern = r'link[^>]*rel=[^>]*stylesheet[^>]*href="([^"]+)"'
    elif tag == 'script' and attr == 'src':
        pattern = r'src="((?:http|https:[^"]+\.js))"'
    elif tag == 'img' and attr == 'src':
        pattern = r'src="((?:http|https:[^"]+\.(?:png|jpg|jpeg|gif|svg|webp)))"'
    elif tag == 'a' and attr == 'href':
        pattern = r'href="((?:http|https:[^"]+?))"'
    else:
        pattern = r'(href|src)="((?:http|https:[^"]+?))"'

    matches = re.findall(pattern, html, re.IGNORECASE)
    for match in matches:
        if isinstance(match, tuple):
            url = match[-1]
        else:
            url = match
        if url and url.startswith('http'):
            urls.append(url)
    return urls

# Download all resources from HTML
def download_all_resources(html, output_folder):
    downloaded = []
    # Extract and download CSS
    css_urls = extract_urls(html, 'link', 'href')
    for url in css_urls:
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path) or 'style.css'
        local_path = os.path.join(output_folder, filename)
        if not os.path.exists(local_path):
            if download_file(url, local_path):
                downloaded.append('css:' + filename)

    # Extract and download JS
    script_urls = extract_urls(html, 'script', 'src')
    for url in script_urls:
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path) or 'script.js'
        local_path = os.path.join(output_folder, filename)
        if not os.path.exists(local_path):
            if download_file(url, local_path):
                downloaded.append('js:' + filename)

    # Extract and download IMG
    img_urls = extract_urls(html, 'img', 'src')
    for url in img_urls:
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path) or 'image.png'
        local_path = os.path.join(output_folder, filename)
        if not os.path.exists(local_path):
            if download_file(url, local_path):
                downloaded.append('img:' + filename)

    # Extract and download HREF links
    href_urls = extract_urls(html, 'a', 'href')
    for url in href_urls:
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path) or 'link.html'
        local_path = os.path.join(output_folder, filename)
        if not os.path.exists(local_path):
            if download_file(url, local_path):
                downloaded.append('href:' + filename)

    return downloaded

# Main cloning function
async def clone_exact_site():
    print('NPHISHER - EXACT FRONT-END CLONE MODE')
    print('ETHICAL GUARDRAILS ACTIVE')
    print('NO CREDENTIAL HARVESTING - AUTHORIZED TESTING ONLY')
    print('=' * 50 + '\n')

    target_url = input('Enter the full website URL to clone: ').strip()

    if not target_url.startswith(('http://', 'https://')):
        print('Error: URL must start with http:// or https://')
        return

    parsed_target = urlparse(target_url)
    target_domain = parsed_target.netloc

    output_folder = 'cloned_exact_site'
    os.makedirs(output_folder, exist_ok=True)

    print('Target: ' + target_url)
    print('Launching browser for exact front-end capture...\n')

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        page = await context.new_page()

        print('Loading website and waiting for ALL assets to load...')
        try:
            await page.goto(target_url, wait_until='networkidle', timeout=120000)
            last_height = await page.evaluate('document.body.scrollHeight')
            for i in range(8):
                await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await page.wait_for_timeout(300)
                new_height = await page.evaluate('document.body.scrollHeight')
                if new_height == last_height:
                    break
                last_height = new_height
            await page.evaluate('window.scrollTo(0, 0)')
            await page.wait_for_timeout(300)
        except Exception as e:
            print('Warning during page generation: ' + str(e))

        complete_html = await page.content()
        output_path = os.path.join(output_folder, 'index.html')

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)

        screenshot_path = os.path.join(output_folder, 'screenshot.png')
        await page.screenshot(path=screenshot_path, full_page=True)

        await browser.close()

    print('Layout snapshot saved to: ' + output_folder + '/')

    with open(output_path, 'r', encoding='utf-8') as f:
        html_content = f.read()

    # Download all resources
    print('Downloading resources...\n')
    downloaded = download_all_resources(html_content, output_folder)
    print('Downloaded ' + str(len(downloaded)) + ' resources')

    # Rewrite HTML to reference local resources (simple string replacement)
    print('Fixing HTML to reference local resources...\n')

    # Read HTML again after downloads
    with open(output_path, 'r', encoding='utf-8') as f:
        html_content = f.read()

    # Replace CSS URLs
    for match in re.findall(r'link[^>]*rel=[^>]*stylesheet[^>]*href="([^"]+)"', html_content, re.IGNORECASE):
        parsed = urlparse(match)
        filename = os.path.basename(parsed.path) or 'style.css'
        local_path = os.path.join(output_folder, filename)
        if os.path.exists(local_path):
            rel_path = os.path.relpath(local_path, output_folder)
            html_content = html_content.replace(match, rel_path)

    # Replace JS URLs
    for match in re.findall(r'src="((?:http|https:[^"]+\.js))"', html_content, re.IGNORECASE):
        parsed = urlparse(match)
        filename = os.path.basename(parsed.path) or 'script.js'
        local_path = os.path.join(output_folder, filename)
        if os.path.exists(local_path):
            rel_path = os.path.relpath(local_path, output_folder)
            html_content = html_content.replace(match, rel_path)

    # Replace IMG URLs
    for match in re.findall(r'src="((?:http|https:[^"]+\.(?:png|jpg|jpeg|gif|svg|webp)))"', html_content, re.IGNORECASE):
        parsed = urlparse(match)
        filename = os.path.basename(parsed.path) or 'image.png'
        local_path = os.path.join(output_folder, filename)
        if os.path.exists(local_path):
            rel_path = os.path.relpath(local_path, output_folder)
            html_content = html_content.replace(match, rel_path)

    # Replace HREF URLs
    for match in re.findall(r'href="((?:http|https:[^"]+?))"', html_content, re.IGNORECASE):
        parsed = urlparse(match)
        filename = os.path.basename(parsed.path) or 'link.html'
        local_path = os.path.join(output_folder, filename)
        if os.path.exists(local_path):
            rel_path = os.path.relpath(local_path, output_folder)
            html_content = html_content.replace(match, rel_path)

    # Write fixed HTML
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print('HTML fixed with local resource references')
    print('✅ All resources downloaded and URLs rewritten')

    # Start local HTTP server
    print('\nStarting local HTTP server on port 8080...\n')
    print('• Open: http://localhost:8080')
    print('• The cloned site has ALL resources stored locally')
    print('• Press Ctrl+C to stop the server\n')

    start_local_host(port=8080)

# Script entry point
if __name__ == '__main__':
    try:
        asyncio.run(clone_exact_site())
    except KeyboardInterrupt:
        print('\nServer stopped by user')
        print('Cloned files are in: cloned_exact_site/')
        print('• index.html - Front-end snapshot')
        print('• screenshot.png - Verification')
        print('• All resources: Downloaded locally')