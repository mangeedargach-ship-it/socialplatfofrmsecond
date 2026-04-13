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
    
    # Create indexes for better performance
    users_collection.create_index('email', unique=True)
    posts_collection.create_index('created_at')
    posts_collection.create_index('author_id')
    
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
        except Exception as e:
            flash('Database connection error.', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not name or not email or not password:
            flash('All fields are required.', 'error')
            return render_template('register.html')
        
        if len(name) < 2:
            flash('Name must be at least 2 characters.', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('register.html')
        
        try:
            if users_collection.find_one({'email': email}):
                flash('Email already registered.', 'error')
                return render_template('register.html')
            
            # Generate unique display ID
            display_id = uuid.uuid4().hex[:8].upper()
            
            user = {
                'name': name,
                'email': email,
                'password': generate_password_hash(password),
                'display_id': display_id,
                'bio': '',
                'location': '',
                'website': '',
                'created_at': datetime.now(),
                'updated_at': datetime.now()
            }
            users_collection.insert_one(user)
            flash('Account created successfully! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'error')
            
    return render_template('register.html')

@app.route('/home')
@login_required
def home():
    posts_cursor = posts_collection.find().sort('created_at', -1)
    posts = []
    for post in posts_cursor:
        date = post.get('created_at')
        formatted_date = date.strftime('%B %d, %Y at %I:%M %p') if isinstance(date, datetime) else "Just now"
        # Check if post is edited
        is_edited = post.get('edited', False)
        edited_text = " (edited)" if is_edited else ""
        posts.append({
            'author_id': str(post.get('author_id', '')),
            'author_name': post.get('author_name', 'Unknown'),
            'content': post.get('content', ''),
            'formatted_date': formatted_date + edited_text,
            '_id': str(post['_id']),
            'created_at': post.get('created_at'),
            'is_edited': is_edited
        })
    
    return render_template('home.html', 
                         name=session.get('user_name'),
                         email=session.get('user_email'),
                         display_id=session.get('user_display_id'),
                         user_id=session.get('user_id'),
                         posts=posts)

@app.route('/create-post', methods=['POST'])
@login_required
def create_post():
    content = request.form.get('post_content', '').strip()
    if not content:
        flash('Post content cannot be empty.', 'error')
    elif len(content) > 500:
        flash('Post content must be less than 500 characters.', 'error')
    else:
        posts_collection.insert_one({
            'author_id': session.get('user_id'),
            'author_name': session.get('user_name'),
            'content': content,
            'created_at': datetime.now(),
            'edited': False,
            'likes': 0,
            'liked_by': []
        })
        flash('Post created successfully!', 'success')
    return redirect(url_for('home'))

# ============ PROFILE FEATURES ============

@app.route('/profile/<user_id>')
@login_required
def profile(user_id):
    # Get user information
    try:
        user = users_collection.find_one({'_id': ObjectId(user_id)})
        if not user:
            flash('User not found!', 'error')
            return redirect(url_for('home'))
    except:
        flash('Invalid user ID.', 'error')
        return redirect(url_for('home'))
    
    # Get user's posts
    user_posts = posts_collection.find({'author_id': user_id}).sort('created_at', -1)
    
    # Format posts
    posts = []
    for post in user_posts:
        date = post.get('created_at')
        formatted_date = date.strftime('%B %d, %Y at %I:%M %p') if isinstance(date, datetime) else "Just now"
        is_edited = post.get('edited', False)
        edited_text = " (edited)" if is_edited else ""
        posts.append({
            'author_name': post.get('author_name', 'Unknown'),
            'content': post.get('content', ''),
            'formatted_date': formatted_date + edited_text,
            '_id': str(post['_id']),
            'created_at': post.get('created_at'),
            'is_edited': is_edited
        })
    
    # Check if viewing own profile
    is_own_profile = (session.get('user_id') == user_id)
    
    # Get post count
    post_count = posts_collection.count_documents({'author_id': user_id})
    
    return render_template('profile.html', 
                         profile_user=user, 
                         posts=posts,
                         is_own_profile=is_own_profile,
                         post_count=post_count)

@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user_id = session.get('user_id')
    user = users_collection.find_one({'_id': ObjectId(user_id)})
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        bio = request.form.get('bio', '').strip()
        location = request.form.get('location', '').strip()
        website = request.form.get('website', '').strip()
        
        if not name:
            flash('Name cannot be empty.', 'error')
        else:
            update_data = {
                'name': name,
                'bio': bio[:200] if bio else '',  # Max 200 characters
                'location': location[:100] if location else '',
                'website': website[:200] if website else '',
                'updated_at': datetime.now()
            }
            users_collection.update_one(
                {'_id': ObjectId(user_id)},
                {'$set': update_data}
            )
            session['user_name'] = name
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile', user_id=user_id))
    
    return render_template('edit_profile.html', user=user)

# ============ POST FEATURES ============

@app.route('/delete-post/<post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    try:
        # Find the post
        post = posts_collection.find_one({'_id': ObjectId(post_id)})
        
        # Check if post exists and user owns it
        if post and post['author_id'] == session.get('user_id'):
            posts_collection.delete_one({'_id': ObjectId(post_id)})
            flash('Post deleted successfully!', 'success')
        else:
            flash('You cannot delete this post!', 'error')
    except Exception as e:
        flash(f'Error deleting post.', 'error')
    
    # Redirect back to previous page if it was profile page
    referer = request.headers.get('Referer')
    if referer and '/profile/' in referer:
        return redirect(referer)
    return redirect(url_for('home'))

@app.route('/edit-post/<post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    try:
        # Find the post
        post = posts_collection.find_one({'_id': ObjectId(post_id)})
        
        # Check if post exists and user owns it
        if not post:
            flash('Post not found!', 'error')
            return redirect(url_for('home'))
        
        if post['author_id'] != session.get('user_id'):
            flash('You cannot edit this post!', 'error')
            return redirect(url_for('home'))
        
        if request.method == 'POST':
            new_content = request.form.get('content', '').strip()
            if not new_content:
                flash('Post content cannot be empty!', 'error')
            elif len(new_content) > 500:
                flash('Content must be less than 500 characters!', 'error')
            else:
                posts_collection.update_one(
                    {'_id': ObjectId(post_id)},
                    {'$set': {
                        'content': new_content,
                        'edited': True,
                        'edited_at': datetime.now()
                    }}
                )
                flash('Post updated successfully!', 'success')
                return redirect(url_for('home'))
        
        return render_template('edit_post.html', post=post)
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('home'))

# ============ LIKE FEATURE ============

@app.route('/like-post/<post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    try:
        post = posts_collection.find_one({'_id': ObjectId(post_id)})
        if not post:
            return jsonify({'success': False, 'error': 'Post not found'}), 404
        
        user_id = session.get('user_id')
        liked_by = post.get('liked_by', [])
        
        if user_id in liked_by:
            # Unlike
            posts_collection.update_one(
                {'_id': ObjectId(post_id)},
                {'$pull': {'liked_by': user_id}, '$inc': {'likes': -1}}
            )
            is_liked = False
        else:
            # Like
            posts_collection.update_one(
                {'_id': ObjectId(post_id)},
                {'$push': {'liked_by': user_id}, '$inc': {'likes': 1}}
            )
            is_liked = True
        
        updated_post = posts_collection.find_one({'_id': ObjectId(post_id)})
        return jsonify({
            'success': True,
            'likes': updated_post.get('likes', 0),
            'is_liked': is_liked
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)