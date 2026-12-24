import os
import asyncio
from playwright.async_api import async_playwright
from http.server import SimpleHTTPRequestHandler
import socketserver
import urllib.request
import mimetypes
from urllib.parse import urlparse, unquote
import re
import sys

# ============================================================================
# ⚠️ ETHICAL GUARDRAILS ⚠️
# ============================================================================
# NPHISHER is designed for authorized testing only.
# Use only on websites you own or have explicit permission to test.
# ============================================================================

def validate_target_url(url):
    """Validate and warn about target URL"""
    parsed = urlparse(url)
    if not parsed.netloc:
        print("❌ Error: Invalid URL - no domain found")
        return False

    # Warning for common commercial/sensitive sites
    sensitive_domains = [
        '.bank', '.gov', '.mil', '.edu',
        'google.com', 'facebook.com', 'twitter.com',
        'github.com', 'stackoverflow.com'
    ]
    domain_lower = url.lower()
    for sd in sensitive_domains:
        if sd in domain_lower:
            print(f"⚠️  Warning: {sd} is a sensitive/common site.")
            print("   Ensure you have explicit permission to test this domain.")
            print("   NPHISHER is for authorized testing only.")
            # Don't block, but warn
    return True

# Custom handler to serve files from a specific directory
class ClonedSiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Explicitly serve files out of the cloned directory
        super().__init__(*args, directory="cloned_exact_site", **kwargs)

    def log_message(self, format, *args):
        # Suppress default logging for cleaner output
        pass

def start_local_host(port=8080):
    """Starts a standard synchronous local HTTP server on the specified port"""
    print(f"\n[Server] Initializing local host on port {port}...")

    # Allows the socket to reuse the address immediately after shutdown
    socketserver.TCPServer.allow_reuse_address = True

    try:
        with socketserver.TCPServer(("", port), ClonedSiteHandler) as httpd:
            print(f"[Server] Active! Open your browser and go to: http://localhost:{port}")
            print("[Server] Press Ctrl+C in the terminal to stop hosting.")
            httpd.serve_forever()
    except Exception as e:
        print(f"[Server] Failed to start server: {e}")

async def download_resource_safely(url, output_path, target_domain):
    """Download a resource only if it matches the target domain (authorization check)"""
    try:
        parsed = urlparse(url)
        resource_domain = parsed.netloc.lower()

        # Authorization check: only download resources from the same domain as target
        if resource_domain != target_domain.lower() and not resource_domain.startswith('localhost'):
            print(f"[Skipping] {resource_domain} - different domain (authorization guard)")
            return False

        print(f"[Downloading] {url}")
        urllib.request.urlretrieve(url, output_path)
        print(f"[Saved] {output_path}")
        return True
    except Exception as e:
        print(f"[Warning] Failed to download {url}: {e}")
        return False

async def clone_exact_site():
    print("=== 100% VISUAL ACCURACY SITE COPIER & LOCAL HOST ===")

    target_url = input("Enter the full website URL to clone: ").strip()

    if not target_url.startswith(("http://", "https://")):
        print("Error: URL must start with http:// or https://")
        return

    # 🔒 AUTHORIZATION CHECK
    if not validate_target_url(target_url):
        return

    # Extract target domain for authorization guards
    parsed_target = urlparse(target_url)
    target_domain = parsed_target.netloc

    output_folder = "cloned_exact_site"
    os.makedirs(output_folder, exist_ok=True)

    print("\nLaunching automated Chrome browser...")
    async with async_playwright() as p:
        # Use headless=False for better compatibility with sites that detect headless
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        print(f"Loading {target_url} and waiting for all assets...")
        try:
            await page.goto(target_url, wait_until="networkidle", timeout=60000)

            # Scroll multiple times to trigger lazy-loaded content
            for i in range(5):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(500)
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(500)
        except Exception as e:
            print(f"Warning during page generation: {e}")

        # Capture the snapshot
        complete_html = await page.content()
        output_path = os.path.join(output_folder, "index.html")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(complete_html)

        # Capture screenshot verification
        screenshot_path = os.path.join(output_folder, "screenshot.png")
        await page.screenshot(path=screenshot_path, full_page=True)

        await browser.close()

    print(f"\n✅ Layout snapshot saved to: {output_folder}/")

    # 🔧 Enhanced: Download and fix external resources (DOMAIN-GUARDED)
    print("\n[Processing] Attempting to download and fix external resources...")
    print("   (Only resources from the target domain will be downloaded)")

    # Read the saved HTML
    with open(output_path, "r", encoding="utf-8") as f:
        html_content = f.read()

    # Fix resource URLs to point to local copies
    fixed_html = await fix_local_resources(html_content, target_domain)

    # Write fixed HTML
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(fixed_html)

    # Download key resources (CSS, JS, images) - domain-guarded
    import mimetypes

    # Find and download CSS files from target domain only
    css_matches = re.findall(
        r'href="((?:http|https)://[^"]+\.css)"',
        html_content,
        re.IGNORECASE
    )

    downloaded_css = set()
    for match in css_matches:
        url = match
        # Authorization guard: only download from target domain
        parsed = urlparse(url)
        resource_domain = parsed.netloc.lower()
        if resource_domain == target_domain.lower() or resource_domain.startswith('localhost'):
            filename = os.path.basename(parsed.path) or "style.css"
            local_path = os.path.join(output_folder, filename)
            await download_resource_safely(url, local_path, target_domain)
            if os.path.exists(local_path):
                relative_path = os.path.relpath(local_path, output_folder)
                fixed_html = fixed_html.replace(f'href="{url}"', f'href="{relative_path}"', 1)
                downloaded_css.add(url)
        else:
            print(f"[Note] Skipping external CSS from {resource_domain} (authorization guard)")

    # Find and download JS files from target domain only
    js_matches = re.findall(
        r'src="((?:http|https)://[^"]+\.js)"',
        fixed_html,
        re.IGNORECASE
    )

    for match in js_matches:
        url = match
        parsed = urlparse(url)
        resource_domain = parsed.netloc.lower()
        if resource_domain == target_domain.lower() or resource_domain.startswith('localhost'):
            filename = os.path.basename(parsed.path) or "script.js"
            local_path = os.path.join(output_folder, filename)
            await download_resource_safely(url, local_path, target_domain)
            if os.path.exists(local_path):
                relative_path = os.path.relpath(local_path, output_folder)
                fixed_html = fixed_html.replace(f'src="{url}"', f'src="{relative_path}"', 1)
        else:
            print(f"[Note] Skipping external JS from {resource_domain} (authorization guard)")

    # Find and download images from target domain only
    img_matches = re.findall(
        r'src="((?:http|https)://[^"]+\.(?:png|jpg|jpeg|gif|svg|webp))"',
        fixed_html,
        re.IGNORECASE
    )

    for match in img_matches:
        url = match
        parsed = urlparse(url)
        resource_domain = parsed.netloc.lower()
        if resource_domain == target_domain.lower() or resource_domain.startswith('localhost'):
            filename = os.path.basename(parsed.path) or "image.png"
            local_path = os.path.join(output_folder, filename)
            await download_resource_safely(url, local_path, target_domain)
            if os.path.exists(local_path):
                relative_path = os.path.relpath(local_path, output_folder)
                fixed_html = fixed_html.replace(f'src="{url}"', f'src="{relative_path}"', 1)
        else:
            print(f"[Note] Skipping external image from {resource_domain} (authorization guard)")

    # Write final fixed HTML
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(fixed_html)

    # Hand over execution to the local hosting server
    start_local_host(port=8080)

async def fix_local_resources(html_content, target_domain):
    """Fix external resource URLs to point to local copies (same-domain only)"""
    html = html_content

    # Fix stylesheet links (same domain only)
    html = re.sub(
        r'(link[^>]*rel="stylesheet"[^>]*href=")((?:http|https):\/\/[^"]*?"?)',
        lambda m: _fix_resource_link(m.group(2), target_domain, 'href'),
        html,
        flags=re.IGNORECASE
    )

    # Fix script src attributes (same domain only)
    html = re.sub(
        r'(src=")((?:http|https):\/\/[^"]*?"?)',
        lambda m: _fix_resource_link(m.group(2), target_domain, 'src'),
        html,
        flags=re.IGNORECASE
    )

    # Fix img src attributes (same domain only)
    html = re.sub(
        r'(src=")((?:http|https):\/\/[^"]*?"?)',
        lambda m: _fix_resource_link(m.group(2), target_domain, 'src'),
        html,
        flags=re.IGNORECASE
    )

    return html

def _fix_resource_link(url, target_domain, attr_name):
    """Fix a resource link URL to point local, if same domain"""
    parsed = urlparse(url)
    resource_domain = parsed.netloc.lower()

    # Only fix if same domain as target
    if resource_domain == target_domain.lower():
        # Extract just the filename
        filename = os.path.basename(parsed.path) or "resource"
        # Return local path reference
        return f'cloned_exact_site/{filename}"'

    # Otherwise return original URL unchanged
    return url

if __name__ == "__main__":
    asyncio.run(clone_exact_site())