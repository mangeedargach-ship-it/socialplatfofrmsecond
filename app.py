import os
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from bson.objectid import ObjectId

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'hawasummaa-dev-key-2024')

# MongoDB Atlas Connection
MONGO_URI = "mongodb+srv://hawasummaa_user:mang123@cluster0.gktkdhn.mongodb.net/?appName=Cluster0"

try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client['hawasummaa']
    users_collection = db['users']
    posts_collection = db['posts']
    
    # Test connection
    client.admin.command('ping')
    print("✅ Connected to MongoDB Atlas successfully!")
    
except Exception as e:
    print(f"❌ MongoDB connection error: {e}")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('home'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        
        try:
            user = users_collection.find_one({'email': email})
            if user and check_password_hash(user['password'], password):
                session['user_id'] = str(user['_id'])
                session['user_name'] = user['name']
                session['user_email'] = user['email']
                session['user_display_id'] = user['display_id']
                flash('Login successful!', 'success')
                return redirect(url_for('home'))
            else:
                flash('Invalid email or password.', 'error')
        except Exception:
            flash('Database connection error.', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('register.html')
        
        try:
            if users_collection.find_one({'email': email}):
                flash('Email already registered.', 'error')
                return redirect(url_for('login'))
            
            user = {
                'name': name,
                'email': email,
                'password': generate_password_hash(password),
                'display_id': uuid.uuid4().hex[:20],
                'created_at': datetime.now()
            }
            users_collection.insert_one(user)
            flash('Account created! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception:
            flash('Registration failed. Check database connection.', 'error')
            
    return render_template('register.html')

@app.route('/home')
@login_required
def home():
    posts_cursor = posts_collection.find().sort('created_at', -1)
    posts = []
    for post in posts_cursor:
        date = post.get('created_at')
        formatted_date = date.strftime('%m/%d/%Y, %I:%M %p') if isinstance(date, datetime) else ""
        posts.append({
            'author_name': post.get('author_name', 'Unknown'),
            'content': post.get('content', ''),
            'formatted_date': formatted_date
        })
    
    return render_template('home.html', 
                         name=session.get('user_name'),
                         email=session.get('user_email'),
                         display_id=session.get('user_display_id'),
                         posts=posts)

@app.route('/create-post', methods=['POST'])
@login_required
def create_post():
    content = request.form.get('post_content', '').strip()
    if content and len(content) <= 500:
        posts_collection.insert_one({
            'author_id': session.get('user_id'),
            'author_name': session.get('user_name'),
            'content': content,
            'created_at': datetime.now()
        })
        flash('Post created!', 'success')
    return redirect(url_for('home'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# THIS IS CRITICAL - Starts the Flask server
if __name__ == '__main__':
    app.run(debug=True)