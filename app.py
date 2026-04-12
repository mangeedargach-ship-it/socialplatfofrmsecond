import os
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from bson.objectid import ObjectId

app = Flask(__name__)
app.secret_key = 'hawasummaa-secret-key-2024'

# MongoDB Connection
MONGO_URI = 'mongodb://localhost:27017/'

try:
    # Connect to MongoDB
    client = MongoClient(MONGO_URI)
    # Test the connection
    client.admin.command('ping')
    print("✅ Connected to MongoDB successfully!")
    
    # Use the hawasummaa database
    db = client['hawasummaa']
    users_collection = db['users']
    posts_collection = db['posts']
    
    # Create indexes
    users_collection.create_index('email', unique=True)
    posts_collection.create_index([('created_at', -1)])
    
    print(f"✅ Using database: hawasummaa")
    print(f"✅ Users in database: {users_collection.count_documents({})}")
    print(f"✅ Posts in database: {posts_collection.count_documents({})}")
    
except Exception as e:
    print(f"❌ MongoDB connection error: {e}")
    print("\nPlease make sure MongoDB is running:")
    print("1. Open PowerShell as Administrator")
    print("2. Run: net start MongoDB")
    print("3. Or run: mongod")
    exit(1)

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
        
        print(f"\n🔐 Login attempt - Email: {email}")
        
        if not email or not password:
            flash('Please fill in all fields.', 'error')
            return render_template('login.html')
        
        try:
            user = users_collection.find_one({'email': email})
            
            if user:
                print(f"✅ User found: {user['name']}")
                if check_password_hash(user['password'], password):
                    session['user_id'] = str(user['_id'])
                    session['user_name'] = user['name']
                    session['user_email'] = user['email']
                    session['user_display_id'] = user['display_id']
                    flash('Login successful! Welcome back.', 'success')
                    print(f"✅ Login successful for: {user['name']}")
                    return redirect(url_for('home'))
                else:
                    print("❌ Password incorrect")
                    flash('Invalid email or password.', 'error')
            else:
                print(f"❌ No user found with email: {email}")
                flash('Invalid email or password.', 'error')
                
        except Exception as e:
            print(f"❌ Login error: {e}")
            flash('An error occurred. Please try again.', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        print(f"\n📝 Registration - Name: {name}, Email: {email}")
        
        # Validation
        if not all([name, email, password, confirm_password]):
            flash('Please fill in all fields.', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('register.html')
        
        try:
            # Check if user exists
            if users_collection.find_one({'email': email}):
                flash('Email already registered. Please login.', 'error')
                return redirect(url_for('login'))
            
            # Create new user
            display_id = uuid.uuid4().hex[:20]
            hashed_password = generate_password_hash(password)
            
            user = {
                'name': name,
                'email': email,
                'password': hashed_password,
                'display_id': display_id,
                'created_at': datetime.now()
            }
            
            result = users_collection.insert_one(user)
            
            print(f"✅ User created in MongoDB!")
            print(f"   ID: {result.inserted_id}")
            print(f"   Name: {name}")
            print(f"   Display ID: {display_id}")
            
            flash('Account created successfully! Please login.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            print(f"❌ Registration error: {e}")
            flash('An error occurred. Please try again.', 'error')
    
    return render_template('register.html')

@app.route('/home')
@login_required
def home():
    # Get all posts
    posts_cursor = posts_collection.find().sort('created_at', -1)
    posts = []
    
    for post in posts_cursor:
        created_at = post.get('created_at')
        if created_at:
            if isinstance(created_at, datetime):
                formatted_date = created_at.strftime('%m/%d/%Y, %I:%M:%S %p')
            else:
                formatted_date = str(created_at)
        else:
            formatted_date = ''
        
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
    
    if not content:
        flash('Post content cannot be empty.', 'error')
        return redirect(url_for('home'))
    
    if len(content) > 500:
        flash('Post content is too long (max 500 characters).', 'error')
        return redirect(url_for('home'))
    
    post = {
        'author_id': session.get('user_id'),
        'author_name': session.get('user_name'),
        'author_email': session.get('user_email'),
        'content': content,
        'created_at': datetime.now()
    }
    
    result = posts_collection.insert_one(post)
    print(f"📝 New post by {session.get('user_name')}")
    
    flash('Post created successfully!', 'success')
    return redirect(url_for('home'))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

# Debug endpoint - Check MongoDB data
@app.route('/debug')
def debug():
    users = list(users_collection.find({}, {'password': 0}))
    posts = list(posts_collection.find({}))
    
    for user in users:
        user['_id'] = str(user['_id'])
        if user.get('created_at'):
            user['created_at'] = user['created_at'].isoformat() if isinstance(user['created_at'], datetime) else str(user['created_at'])
    
    for post in posts:
        post['_id'] = str(post['_id'])
        if post.get('created_at'):
            post['created_at'] = post['created_at'].isoformat() if isinstance(post['created_at'], datetime) else str(post['created_at'])
    
    return jsonify({
        'users': users,
        'posts': posts,
        'users_count': len(users),
        'posts_count': len(posts)
    })

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 Hawasummaa with MongoDB")
    print("="*50)
    print(f"📦 Database: hawasummaa (MongoDB)")
    print(f"🌐 Server: http://localhost:5000")
    print(f"🔍 Debug: http://localhost:5000/debug")
    print("="*50 + "\n")
    app.run(debug=True, host='0.0.0.0', port=5000)