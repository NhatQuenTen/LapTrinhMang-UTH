# app.py - Main FastAPI application
from fastapi import FastAPI, HTTPException, Form, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
import asyncio
import aiofiles
import json
import os
from datetime import datetime
import uuid
# NEW: URL fetch helpers
import re
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from urllib.parse import urljoin  # NEW

app = FastAPI(title="News Website", description="Async News Management System")

# Data models
class NewsArticle(BaseModel):
    id: str
    title: str
    content: str
    category: str
    author: str
    created_at: str
    summary: str

class Category(BaseModel):
    name: str
    count: int

# In-memory storage (in production, use a database)
news_storage = {}
categories_storage = set()

# Async file operations
async def save_to_file(filename: str, data: dict):
    """Asynchronously save data to JSON file"""
    async with aiofiles.open(filename, 'w') as f:
        await f.write(json.dumps(data, indent=2))

async def load_from_file(filename: str):
    """Asynchronously load data from JSON file"""
    try:
        async with aiofiles.open(filename, 'r') as f:
            content = await f.read()
            return json.loads(content)
    except FileNotFoundError:
        return {}

# Initialize data on startup
@app.on_event("startup")
async def startup_event():
    """Load existing data on startup"""
    global news_storage, categories_storage
    
    # Create data directory if it doesn't exist
    os.makedirs('data', exist_ok=True)
    
    # Load news articles
    news_data = await load_from_file('data/news.json')
    news_storage.update(news_data)
    
    # Rebuild categories
    categories_storage = set(article['category'] for article in news_storage.values())
    
    print(f"Loaded {len(news_storage)} articles with {len(categories_storage)} categories")

# API Endpoints
@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Serve the main HTML page"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>News Website</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: 'Arial', sans-serif;
                line-height: 1.6;
                color: #333;
                background-color: #f4f4f4;
            }
            
            .container {
                max-width: 1200px;
                margin: 0 auto;
                padding: 0 20px;
            }
            
            header {
                background: #2c3e50;
                color: white;
                padding: 1rem 0;
                box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            }
            
            .header-content {
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            
            h1 {
                font-size: 2rem;
            }
            
            .upload-btn {
                background: #3498db;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
                transition: background 0.3s;
            }
            
            .upload-btn:hover {
                background: #2980b9;
            }
            
            .main-content {
                display: grid;
                grid-template-columns: 250px 1fr;
                gap: 20px;
                margin-top: 20px;
            }
            
            .sidebar {
                background: white;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                height: fit-content;
            }
            
            .sidebar h3 {
                margin-bottom: 15px;
                color: #2c3e50;
                border-bottom: 2px solid #3498db;
                padding-bottom: 5px;
            }
            
            .category-item {
                display: flex;
                justify-content: space-between;
                padding: 10px;
                margin: 5px 0;
                background: #ecf0f1;
                border-radius: 5px;
                cursor: pointer;
                transition: background 0.3s;
            }
            
            .category-item:hover, .category-item.active {
                background: #3498db;
                color: white;
            }
            
            .category-count {
                font-size: 12px;
                opacity: 0.8;
            }
            
            .content {
                background: white;
                border-radius: 8px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            
            .news-grid {
                display: grid;
                gap: 20px;
                padding: 20px;
            }
            
            .news-card {
                border: 1px solid #ddd;
                border-radius: 8px;
                padding: 20px;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
            }
            
            .news-card:hover {
                transform: translateY(-2px);
                box-shadow: 0 4px 15px rgba(0,0,0,0.1);
            }
            
            .news-title {
                font-size: 1.3rem;
                font-weight: bold;
                margin-bottom: 10px;
                color: #2c3e50;
            }
            
            .news-meta {
                font-size: 12px;
                color: #7f8c8d;
                margin-bottom: 10px;
            }
            
            .news-summary {
                color: #555;
                line-height: 1.5;
            }
            
            .loading {
                text-align: center;
                padding: 40px;
                color: #7f8c8d;
            }
            
            /* Modal styles */
            .modal {
                display: none;
                position: fixed;
                z-index: 1000;
                left: 0;
                top: 0;
                width: 100%;
                height: 100%;
                background-color: rgba(0,0,0,0.5);
            }
            
            .modal-content {
                background-color: white;
                margin: 5% auto;
                padding: 20px;
                border-radius: 8px;
                width: 90%;
                max-width: 600px;
                max-height: 80vh;
                overflow-y: auto;
            }
            
            .close {
                color: #aaa;
                float: right;
                font-size: 28px;
                font-weight: bold;
                cursor: pointer;
            }
            
            .close:hover {
                color: black;
            }
            
            .form-group {
                margin-bottom: 15px;
            }
            
            .form-group label {
                display: block;
                margin-bottom: 5px;
                font-weight: bold;
            }
            
            .form-group input, .form-group textarea, .form-group select {
                width: 100%;
                padding: 8px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 14px;
            }
            
            .form-group textarea {
                height: 100px;
                resize: vertical;
            }
            
            .form-group input[name="content"] {
                height: 200px;
            }
            
            .submit-btn {
                background: #27ae60;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
            }
            
            .submit-btn:hover {
                background: #229954;
            }
            
            .article-view {
                padding: 20px;
                display: none;
            }
            
            .article-title {
                font-size: 2rem;
                margin-bottom: 15px;
                color: #2c3e50;
            }
            
            .article-meta {
                margin-bottom: 20px;
                padding-bottom: 10px;
                border-bottom: 1px solid #eee;
                color: #7f8c8d;
            }
            
            .article-content {
                font-size: 1.1rem;
                line-height: 1.7;
                margin-bottom: 20px;
            }
            
            .back-btn {
                background: #95a5a6;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
            }
            
            .back-btn:hover {
                background: #7f8c8d;
            }
            
            .delete-btn {
                background: #e74c3c;
                color: #fff;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
                margin-left: 8px;
            }
            
            .delete-btn:hover { background: #c0392b; }
            
            @media (max-width: 768px) {
                .main-content {
                    grid-template-columns: 1fr;
                }
                
                .header-content {
                    flex-direction: column;
                    gap: 10px;
                }
            }
        </style>
    </head>
    <body>
        <header>
            <div class="container">
                <div class="header-content">
                    <!-- CHANGED: page title -->
                    <h1>📰 Nhat news</h1>
                    <button class="upload-btn" onclick="openUploadModal()">+ Đăng tin</button>
                </div>
            </div>
        </header>

        <div class="container">
            <div class="main-content">
                <aside class="sidebar">
                    <h3>Danh mục</h3>
                    <div class="category-item active" onclick="selectCategory('all')">
                        <span>Tất cả tin tức</span>
                        <span class="category-count" id="all-count">0</span>
                    </div>
                    <div id="categories-list"></div>
                </aside>

                <main class="content">
                    <div id="news-list" class="news-grid">
                        <div class="loading">Đang tải tin tức...</div>
                    </div>
                    
                    <div id="article-view" class="article-view">
                        <button class="back-btn" onclick="showNewsList()">← Quay lại</button>
                        <button class="delete-btn" onclick="deleteArticle()">Xóa bài viết</button>
                        <div id="article-content"></div>
                    </div>
                </main>
            </div>
        </div>

        <!-- Upload Modal -->
        <div id="uploadModal" class="modal">
            <div class="modal-content">
                <span class="close" onclick="closeUploadModal()">&times;</span>
                <h2>Đăng tin tức mới</h2>
                <form id="uploadForm">
                    <!-- NEW: allow posting via link -->
                    <div class="form-group">
                        <label for="source_url">Liên kết bài báo (tùy chọn):</label>
                        <input type="url" id="source_url" name="source_url" placeholder="https://...">
                    </div>
                    <div class="form-group">
                        <label for="title">Tiêu đề:</label>
                        <input type="text" id="title" name="title">
                    </div>
                    
                    <div class="form-group">
                        <label for="category">Danh mục:</label>
                        <select id="category" name="category">
                            <option value="">Chọn danh mục (bỏ trống sẽ là 'Liên kết')</option>
                            <optgroup label="Tin tức chính">
                                <option value="Trang chủ">Trang chủ</option>
                                <option value="VnE-GO">VnE-GO</option>
                                <option value="Giải trí">Giải trí</option>
                                <option value="Ý kiến">Ý kiến</option>
                                <option value="Mới nhất">Mới nhất</option>
                            </optgroup>
                            <optgroup label="Chủ đề">
                                <option value="Ảnh">Ảnh</option>
                                <option value="Thời sự">Thời sự</option>
                                <option value="Pháp luật">Pháp luật</option>
                                <option value="Tâm sự">Tâm sự</option>
                                <option value="Xem nhiều">Xem nhiều</option>
                                <option value="Infographics">Infographics</option>
                                <option value="Thế giới">Thế giới</option>
                                <option value="Bất động sản">Bất động sản</option>
                                <option value="Đời sống">Đời sống</option>
                                <option value="Tin nóng">Tin nóng</option>
                                <option value="Kinh doanh">Kinh doanh</option>
                                <option value="Sức khỏe">Sức khỏe</option>
                                <option value="Xe">Xe</option>
                            </optgroup>
                            <optgroup label="Chuyên mục">
                                <option value="Khoa học công nghệ">Khoa học công nghệ</option>
                                <option value="Thể thao">Thể thao</option>
                                <option value="Du lịch">Du lịch</option>
                                <option value="Newsletter">Newsletter</option>
                                <option value="Góc nhìn">Góc nhìn</option>
                                <option value="Giáo dục">Giáo dục</option>
                                <option value="Thư giãn">Thư giãn</option>
                                <option value="Lịch vạn niên">Lịch vạn niên</option>
                                <option value="Rao vặt">Rao vặt</option>
                            </optgroup>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label for="author">Tác giả:</label>
                        <input type="text" id="author" name="author">
                    </div>
                    
                    <div class="form-group">
                        <label for="summary">Tóm tắt:</label>
                        <textarea id="summary" name="summary" placeholder="Tóm tắt ngắn gọn về bài viết..."></textarea>
                    </div>
                    
                    <div class="form-group">
                        <label for="content">Nội dung:</label>
                        <textarea id="content" name="content" placeholder="Nội dung đầy đủ của bài viết..." style="height: 200px;"></textarea>
                    </div>
                    
                    <button type="submit" class="submit-btn">Đăng bài viết</button>
                </form>
            </div>
        </div>

        <script>
            let currentCategory = 'all';
            let newsData = [];
            // NEW: track current article id for deletion
            let currentArticleId = null;
            
            // Async function to fetch news
            async function fetchNews(category = 'all') {
                try {
                    const response = await fetch(`/api/news${category !== 'all' ? `?category=${category}` : ''}`);
                    const data = await response.json();
                    newsData = data;
                    displayNews(data);
                } catch (error) {
                    console.error('Error fetching news:', error);
                    document.getElementById('news-list').innerHTML = '<div class="loading">Lỗi khi tải tin tức</div>';
                }
            }
            
            // Async function to fetch categories
            async function fetchCategories() {
                try {
                    const response = await fetch('/api/categories');
                    const categories = await response.json();
                    displayCategories(categories);
                } catch (error) {
                    console.error('Error fetching categories:', error);
                }
            }
            
            // Display news articles
            function displayNews(news) {
                const newsContainer = document.getElementById('news-list');
                
                if (news.length === 0) {
                    newsContainer.innerHTML = '<div class="loading">Không tìm thấy tin tức nào</div>';
                    return;
                }
                
                const newsHTML = news.map(article => `
                    <div class="news-card" onclick="viewArticle('${article.id}')">
                        <div class="news-title">${article.title}</div>
                        <div class="news-meta">
                            Bởi ${article.author} | ${article.category} | ${new Date(article.created_at).toLocaleDateString('vi-VN')}
                        </div>
                        <div class="news-summary">${article.summary}</div>
                    </div>
                `).join('');
                
                newsContainer.innerHTML = newsHTML;
            }
            
            // Display categories
            function displayCategories(categories) {
                const categoriesContainer = document.getElementById('categories-list');
                const totalCount = categories.reduce((sum, cat) => sum + cat.count, 0);
                
                // Update all news count
                document.getElementById('all-count').textContent = totalCount;
                
                const categoriesHTML = categories.map(category => `
                    <div class="category-item" onclick="selectCategory('${category.name}')">
                        <span>${category.name}</span>
                        <span class="category-count">${category.count}</span>
                    </div>
                `).join('');
                
                categoriesContainer.innerHTML = categoriesHTML;
            }
            
            // Select category
            async function selectCategory(category) {
                currentCategory = category;
                
                // Update active category
                document.querySelectorAll('.category-item').forEach(item => {
                    item.classList.remove('active');
                });
                
                event.target.classList.add('active');
                
                // Fetch and display news for selected category
                await fetchNews(category);
            }
            
            // View article
            async function viewArticle(articleId) {
                try {
                    const response = await fetch(`/api/news/${articleId}`);
                    const article = await response.json();
                    currentArticleId = articleId;
                    // If content is HTML, render as-is; else convert newlines to <br>
                    const body = /<[^>]+>/.test(article.content)
                      ? article.content
                      : article.content.replace(/\\n/g, '<br><br>');
                    const articleContent = `
                        <div class="article-title">${article.title}</div>
                        <div class="article-meta">
                            Bởi ${article.author} | ${article.category} | ${new Date(article.created_at).toLocaleDateString('vi-VN')}
                        </div>
                        <div class="article-content">${body}</div>
                    `;
                    document.getElementById('article-content').innerHTML = articleContent;
                    document.getElementById('news-list').style.display = 'none';
                    document.getElementById('article-view').style.display = 'block';
                } catch (error) {
                    console.error('Error fetching article:', error);
                    alert('Lỗi khi tải bài viết');
                }
            }
            
            // Show news list
            function showNewsList() {
                document.getElementById('news-list').style.display = 'grid';
                document.getElementById('article-view').style.display = 'none';
                currentArticleId = null; // NEW: reset id
            }
            
            // NEW: delete current article
            async function deleteArticle() {
                if (!currentArticleId) return;
                if (!confirm('Bạn có chắc muốn xóa bài viết này?')) return;
                try {
                    const res = await fetch(`/api/news/${currentArticleId}`, { method: 'DELETE' });
                    if (res.ok) {
                        alert('Đã xóa bài viết');
                        currentArticleId = null;
                        showNewsList();
                        await fetchCategories();
                        await fetchNews(currentCategory);
                    } else {
                        const err = await res.json().catch(() => ({ detail: 'Lỗi khi xóa' }));
                        alert(err.detail || 'Lỗi khi xóa');
                    }
                } catch (e) {
                    alert('Lỗi khi xóa');
                }
            }

            // Modal functions
            function openUploadModal() {
                document.getElementById('uploadModal').style.display = 'block';
            }
            
            function closeUploadModal() {
                document.getElementById('uploadModal').style.display = 'none';
                document.getElementById('uploadForm').reset();
            }
            
            // Handle form submission
            document.getElementById('uploadForm').addEventListener('submit', async function(e) {
                e.preventDefault();
                
                const formData = new FormData();
                formData.append('source_url', document.getElementById('source_url').value || '');
                formData.append('title', document.getElementById('title').value || '');
                formData.append('category', document.getElementById('category').value || '');
                formData.append('author', document.getElementById('author').value || '');
                formData.append('summary', document.getElementById('summary').value || '');
                formData.append('content', document.getElementById('content').value || '');
                
                try {
                    const response = await fetch('/api/news', {
                        method: 'POST',
                        body: formData
                    });
                    
                    if (response.ok) {
                        alert('Bài viết đã được đăng thành công!');
                        closeUploadModal();
                        await fetchNews(currentCategory);
                        await fetchCategories();
                    } else {
                        alert('Lỗi khi đăng bài viết');
                    }
                } catch (error) {
                    console.error('Error uploading article:', error);
                    alert('Lỗi khi đăng bài viết');
                }
            });
            
            // Close modal when clicking outside
            window.onclick = function(event) {
                const modal = document.getElementById('uploadModal');
                if (event.target === modal) {
                    closeUploadModal();
                }
            }
            
            // Initialize the app
            async function initApp() {
                await fetchCategories();
                await fetchNews();
            }
            
            // Start the application
            initApp();
        </script>
    </body>
    </html>
    """

@app.get("/api/news")
async def get_news(category: Optional[str] = None):
    """Get news articles, optionally filtered by category"""
    await asyncio.sleep(0.1)  # Simulate async database operation
    
    articles = list(news_storage.values())
    
    if category and category != 'all':
        articles = [article for article in articles if article['category'].lower() == category.lower()]
    
    # Sort by creation date (newest first)
    articles.sort(key=lambda x: x['created_at'], reverse=True)
    
    return articles

@app.get("/api/news/{article_id}")
async def get_article(article_id: str):
    """Get a specific article by ID"""
    await asyncio.sleep(0.1)  # Simulate async database operation
    
    if article_id not in news_storage:
        raise HTTPException(status_code=404, detail="Article not found")
    
    return news_storage[article_id]

@app.get("/api/categories")
async def get_categories():
    """Get all categories with article counts"""
    await asyncio.sleep(0.1)  # Simulate async database operation
    
    category_counts = {}
    for article in news_storage.values():
        category = article['category']
        category_counts[category] = category_counts.get(category, 0) + 1
    
    categories = [
        {"name": name, "count": count}
        for name, count in sorted(category_counts.items())
    ]
    
    return categories

# NEW/UPDATED: simple async URL metadata + full content fetcher (no external deps)
async def fetch_url_metadata(url: str) -> dict:
    def _fetch_html():
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=15) as resp:
                data = resp.read()
                try:
                    return data.decode("utf-8", errors="ignore")
                except Exception:
                    return data.decode("latin-1", errors="ignore")
        except Exception:
            return ""
    html = await asyncio.to_thread(_fetch_html)
    meta = {"title": "", "summary": "", "author": "", "content": ""}

    if not html:
        return meta

    # Remove scripts/styles/noscript for cleaner parsing
    cleaned = re.sub(r'<(script|style|noscript)[\s\S]*?</\1>', '', html, flags=re.I)

    # Title
    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]*content=["\'](.*?)["\']', cleaned, re.I | re.S)
    if m:
        meta["title"] = m.group(1).strip()
    if not meta["title"]:
        m = re.search(r'<title[^>]*>(.*?)</title>', cleaned, re.I | re.S)
        if m:
            meta["title"] = re.sub(r"\s+", " ", m.group(1)).strip()

    # Description/Summary
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\'](.*?)["\']', cleaned, re.I | re.S)
    if not m:
        m = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]*content=["\'](.*?)["\']', cleaned, re.I | re.S)
    if m:
        meta["summary"] = re.sub(r"\s+", " ", m.group(1)).strip()

    # Author
    m = re.search(r'<meta[^>]+name=["\']author["\'][^>]*content=["\'](.*?)["\']', cleaned, re.I | re.S)
    if m:
        meta["author"] = re.sub(r"\s+", " ", m.group(1)).strip()

    # Try to extract main article HTML
    content_html = ""
    # 1) <article>...</article>
    m = re.search(r'<article[^>]*>([\s\S]*?)</article>', cleaned, re.I)
    if m:
        content_html = m.group(1)
    else:
        # 2) Common content containers by class/id
        candidates = [
            r'<div[^>]+class=["\'][^"\']*(article-body|article__content|post-content|entry-content|content-body|news-content|main-content)[^"\']*["\'][^>]*>([\s\S]*?)</div>',
            r'<section[^>]+class=["\'][^"\']*(article-body|content|main-content)[^"\']*["\'][^>]*>([\s\S]*?)</section>',
            r'<div[^>]+id=["\'](article-body|content|main|main-content|body-content)["\'][^>]*>([\s\S]*?)</div>',
        ]
        for pat in candidates:
            m = re.search(pat, cleaned, re.I)
            if m:
                # last group is the inner content
                content_html = m.groups()[-1]
                break

    if not content_html:
        # 3) Fallback: join first N paragraphs
        paras = re.findall(r'<p[^>]*>([\s\S]*?)</p>', cleaned, re.I)
        if paras:
            content_html = "".join(f"<p>{p}</p>" for p in paras[:20])

    # As a last resort, take body inner HTML
    if not content_html:
        m = re.search(r'<body[^>]*>([\s\S]*?)</body>', cleaned, re.I)
        if m:
            content_html = m.group(1)

    # Sanitize: remove remaining script/style tags again (safety)
    content_html = re.sub(r'<(script|style|noscript)[\s\S]*?</\1>', '', content_html, flags=re.I)

    # Make src/href absolute
    def _absolutize_attrs(html_snippet: str) -> str:
        def repl_src(match):
            prefix, url_val, suffix = match.group(1), match.group(2), match.group(3)
            return f'{prefix}{urljoin(url, url_val)}{suffix}'
        # href
        html_snippet = re.sub(r'(\shref\s*=\s*["\'])([^"\']+)(["\'])', repl_src, html_snippet, flags=re.I)
        # src
        html_snippet = re.sub(r'(\ssrc\s*=\s*["\'])([^"\']+)(["\'])', repl_src, html_snippet, flags=re.I)
        return html_snippet

    content_html = _absolutize_attrs(content_html).strip();
    meta["content"] = content_html
    return meta

@app.post("/api/news")
async def create_article(
    title: str = Form(""),
    content: str = Form(""),
    category: str = Form(""),
    author: str = Form(""),
    summary: str = Form(""),
    source_url: Optional[str] = Form(None)
):
    """Create a new news article (supports link-based posting via source_url)"""
    # Normalize inputs
    title = (title or "").strip()
    content = (content or "").strip()
    category = (category or "").strip()
    author = (author or "").strip()
    summary = (summary or "").strip()
    source_url = (source_url or "").strip() or None

    # If posting via link, auto-populate and include full content HTML
    if source_url:
        meta = await fetch_url_metadata(source_url)
        # Prefer fetched full content when a URL is provided
        fetched_content = meta.get("content") or ""
        if fetched_content:
            content = fetched_content
        if not title:
            title = meta.get("title") or "Bài báo"
        if not summary:
            # Derive from meta or strip tags from content
            text_preview = re.sub(r"<[^>]+>", " ", fetched_content) if fetched_content else ""
            text_preview = re.sub(r"\s+", " ", text_preview).strip()
            summary = meta.get("summary") or (text_preview[:300] + ("..." if len(text_preview) > 300 else "")) or f"Nguồn: {source_url}"
        if not author:
            author = meta.get("author") or "Nguồn ngoài"
        if not category:
            category = "Liên kết"

    # Minimal validation
    if not title and not content:
        raise HTTPException(status_code=400, detail="Thiếu dữ liệu bài viết")

    # Generate unique ID
    article_id = str(uuid.uuid4())
    article = {
        "id": article_id,
        "title": title,
        "content": content,  # may be HTML
        "category": category or "Khác",
        "author": author or "Không rõ",
        "summary": summary or ((content[:200] + "...") if isinstance(content, str) else ""),
        "created_at": datetime.now().isoformat()
    }
    if source_url:
        article["source_url"] = source_url

    # Store and persist
    news_storage[article_id] = article
    if article["category"]:
        categories_storage.add(article["category"])
    asyncio.create_task(save_to_file('data/news.json', news_storage))
    return {"message": "Article created successfully", "id": article_id}

# NEW: delete an article by ID
@app.delete("/api/news/{article_id}")
async def delete_article(article_id: str):
    await asyncio.sleep(0)
    article = news_storage.pop(article_id, None)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    # Update categories set if needed
    cat = article.get("category")
    if cat and not any(a.get("category") == cat for a in news_storage.values()):
        categories_storage.discard(cat)
    # Persist changes
    asyncio.create_task(save_to_file('data/news.json', news_storage))
    return {"message": "Article deleted successfully"}

# Run the application
if __name__ == "__main__":
    import uvicorn
    
    print("🚀 Starting News Website Application...")
    print("📰 Visit http://localhost:8000 to access the news website")
    print("🔧 API documentation available at http://localhost:8000/docs")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)