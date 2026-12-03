import hashlib
import hmac
import os
import shutil
import uuid
from datetime import datetime
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from database import SessionLocal, engine, get_db
from models import Base, Post, User
from seed import hash_password, run_seed
from utils import estimate_reading_time, generate_slug, render_markdown

Base.metadata.create_all(bind=engine)


def init_default_data():
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            run_seed()
    finally:
        db.close()


init_default_data()

app = FastAPI(title="Circuit & Code - Multi-User Blog")

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "kunci-lokal-sementara-ganti-di-render"),
)

os.makedirs("static/uploads", exist_ok=True)
os.makedirs("templates", exist_ok=True)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        salt, original_hash = stored_hash.split("$", 1)
        new_hash = hashlib.pbkdf2_hmac(
            "sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000
        ).hex()
        return hmac.compare_digest(new_hash, original_hash)
    except ValueError:
        return False


def ensure_unique_slug(db: Session, title: str, exclude_id: Optional[int] = None) -> str:
    base_slug = generate_slug(title) or "artikel"
    slug = base_slug
    counter = 2
    while True:
        query = db.query(Post).filter(Post.slug == slug)
        if exclude_id is not None:
            query = query.filter(Post.id != exclude_id)
        if not query.first():
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1


def parse_custom_date(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str or not date_str.strip():
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d")
    except ValueError:
        return None


def save_uploaded_image(upload: Optional[UploadFile]) -> Optional[str]:
    if not upload or not upload.filename:
        return None
    ext = os.path.splitext(upload.filename)[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        return None
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join("static", "uploads", filename)
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)
    return f"/static/uploads/{filename}"


# --- RUTE PUBLIK (Semua Artikel Terbit dari Semua Penulis) ---
@app.get("/")
def home(
    request: Request,
    q: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Post).filter(Post.is_published.is_(True))

    if category:
        query = query.filter(Post.category == category)

    if q:
        keyword = f"%{q.strip()}%"
        query = query.filter(
            or_(Post.title.ilike(keyword), Post.summary.ilike(keyword))
        )

    posts = query.order_by(Post.created_at.desc()).all()

    raw_categories = (
        db.query(Post.category)
        .filter(Post.is_published.is_(True))
        .distinct()
        .all()
    )
    categories = [row[0] for row in raw_categories]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "posts": posts,
            "categories": categories,
            "selected_category": category,
            "search_query": q or "",
        },
    )


@app.get("/posts/{slug}")
def post_detail(
    request: Request,
    slug: str,
    db: Session = Depends(get_db),
):
    post = (
        db.query(Post)
        .filter(Post.slug == slug, Post.is_published.is_(True))
        .first()
    )

    if not post:
        raise HTTPException(status_code=404, detail="Artikel tidak ditemukan")

    content_html = render_markdown(post.content_md)

    return templates.TemplateResponse(
        request=request,
        name="post_detail.html",
        context={
            "post": post,
            "content_html": content_html,
        },
    )


# --- AUTENTIKASI & PENDAFTARAN BEBAS ---
@app.get("/register")
def register_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return templates.TemplateResponse(request=request, name="register.html")


@app.post("/register")
def register_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_username = username.strip()
    if db.query(User).filter(User.username == clean_username).first():
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": f"Username '{clean_username}' sudah dipakai."},
            status_code=400,
        )

    new_user = User(
        username=clean_username,
        password_hash=hash_password(password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    request.session["user_id"] = new_user.id
    request.session["username"] = new_user.username
    return RedirectResponse(url="/dashboard", status_code=303)


@app.get("/login")
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return templates.TemplateResponse(request=request, name="login.html")


@app.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip()).first()

    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Username atau password salah."},
            status_code=401,
        )

    request.session["user_id"] = user.id
    request.session["username"] = user.username
    return RedirectResponse(url="/dashboard", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


# --- WORKSPACE PENULIS (Hanya Memanipulasi Milik Sendiri) ---
@app.get("/dashboard")
def user_dashboard(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    # Filter ketat: hanya tarik artikel dengan user_id milik pengguna yang sedang login
    my_posts = (
        db.query(Post)
        .filter(Post.user_id == user_id)
        .order_by(Post.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "posts": my_posts,
            "admin_user": request.session.get("username"),
        },
    )


@app.post("/dashboard/upload-image")
def upload_inline_image(
    request: Request,
    image_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    saved_path = save_uploaded_image(image_file)
    my_posts = (
        db.query(Post)
        .filter(Post.user_id == user_id)
        .order_by(Post.created_at.desc())
        .all()
    )
    md_snippet = f"![Deskripsi gambar]({saved_path})" if saved_path else None

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "posts": my_posts,
            "admin_user": request.session.get("username"),
            "uploaded_md": md_snippet,
        },
    )


@app.get("/dashboard/posts/new")
def new_post_page(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="post_form.html",
        context={"post": None},
    )


@app.post("/dashboard/posts/new")
def create_post(
    request: Request,
    title: str = Form(...),
    category: str = Form(...),
    summary: str = Form(...),
    content_md: str = Form(...),
    cover_url: Optional[str] = Form(None),
    cover_file: Optional[UploadFile] = File(None),
    created_at: Optional[str] = Form(None),
    is_published: bool = Form(False),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    custom_date = parse_custom_date(created_at)
    uploaded_cover = save_uploaded_image(cover_file)

    new_post = Post(
        user_id=user_id,  # Diambil dari sesi server, bukan dari input form HTML
        title=title.strip(),
        slug=ensure_unique_slug(db, title),
        category=category.strip(),
        cover_image=uploaded_cover or (cover_url.strip() if cover_url else None),
        summary=summary.strip(),
        content_md=content_md,
        reading_time=estimate_reading_time(content_md),
        is_published=is_published,
        created_at=custom_date if custom_date else datetime.utcnow(),
    )
    db.add(new_post)
    db.commit()
    return RedirectResponse(url="/dashboard", status_code=303)


@app.get("/dashboard/posts/{post_id}/edit")
def edit_post_page(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Artikel tidak ditemukan")
    if post.user_id != user_id:
        raise HTTPException(status_code=403, detail="Kamu tidak berhak mengedit artikel milik pengguna lain")

    return templates.TemplateResponse(
        request=request,
        name="post_form.html",
        context={"post": post},
    )


@app.post("/dashboard/posts/{post_id}/edit")
def update_post(
    request: Request,
    post_id: int,
    title: str = Form(...),
    category: str = Form(...),
    summary: str = Form(...),
    content_md: str = Form(...),
    cover_url: Optional[str] = Form(None),
    cover_file: Optional[UploadFile] = File(None),
    created_at: Optional[str] = Form(None),
    is_published: bool = Form(False),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Artikel tidak ditemukan")
    if post.user_id != user_id:
        raise HTTPException(status_code=403, detail="Kamu tidak berhak mengedit artikel milik pengguna lain")

    custom_date = parse_custom_date(created_at)
    uploaded_cover = save_uploaded_image(cover_file)

    post.title = title.strip()
    post.slug = ensure_unique_slug(db, title, exclude_id=post.id)
    post.category = category.strip()
    if uploaded_cover:
        post.cover_image = uploaded_cover
    elif cover_url is not None:
        post.cover_image = cover_url.strip() or None
    post.summary = summary.strip()
    post.content_md = content_md
    post.reading_time = estimate_reading_time(content_md)
    post.is_published = is_published
    if custom_date:
        post.created_at = custom_date

    db.commit()
    return RedirectResponse(url="/dashboard", status_code=303)


@app.post("/dashboard/posts/{post_id}/delete")
def delete_post(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Artikel tidak ditemukan")
    if post.user_id != user_id:
        raise HTTPException(status_code=403, detail="Kamu tidak berhak menghapus artikel milik pengguna lain")

    db.delete(post)
    db.commit()
    return RedirectResponse(url="/dashboard", status_code=303)