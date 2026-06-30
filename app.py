import os
import re
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
try:
    from groq import Groq
except ImportError:
    Groq = None

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'default_secret_key_for_dev_only_12345')
DATABASE = os.path.join(app.root_path, 'database.db')

# Helper: Database connection
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# Helper: Initialize database
def init_db():
    with app.app_context():
        db = get_db()
        # Create users table
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        # Create financial_details table
        db.execute('''
            CREATE TABLE IF NOT EXISTS financial_details (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                monthly_income REAL NOT NULL,
                monthly_expenses REAL NOT NULL,
                emi REAL NOT NULL,
                savings REAL NOT NULL,
                investments REAL NOT NULL,
                financial_goal TEXT NOT NULL,
                additional_notes TEXT,
                report TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        ''')
        db.commit()

# Helper: Simple Markdown to HTML parser
def markdown_to_html(text):
    if not text:
        return ""
    # Convert bold **text** to <strong>text</strong>
    text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)
    # Convert italic *text* to <em>text</em>
    text = re.sub(r'\*(.*?)\*', r'<em>\1</em>', text)
    
    # Split text into lines to identify bullets and paragraphs
    lines = text.split('\n')
    in_list = False
    html_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        
        # Check for bullet points starting with - or * or •
        if stripped.startswith('- ') or stripped.startswith('* ') or stripped.startswith('• '):
            if not in_list:
                html_lines.append('<ul class="report-list">')
                in_list = True
            content = stripped[2:]
            html_lines.append(f'<li>{content}</li>')
        else:
            if in_list:
                html_lines.append('</ul>')
                in_list = False
            
            # Sub-headers (like Needs:, Wants:)
            if stripped.startswith('### '):
                html_lines.append(f'<h4 class="report-sub-title">{stripped[4:]}</h4>')
            elif stripped.startswith('## '):
                html_lines.append(f'<h3 class="report-section-title">{stripped[3:]}</h3>')
            else:
                html_lines.append(f'<p class="report-text">{stripped}</p>')
                
    if in_list:
        html_lines.append('</ul>')
        
    return '\n'.join(html_lines)

# Helper: Parse numerical score from text
def extract_score(text):
    if not text:
        return 70
    # Try finding "X/100" first
    match = re.search(r'(\d+)\s*/\s*100', text)
    if match:
        return int(match.group(1))
    # Look for any 1 to 3 digit number and make sure it is <= 100
    numbers = re.findall(r'\b(\d{1,3})\b', text)
    for num in numbers:
        val = int(num)
        if 0 <= val <= 100:
            return val
    return 70  # Default fallback

# Helper: Parse report sections
def parse_report(markdown_text):
    sections = {
        'health_score': '',
        'spending_analysis': '',
        'savings_score': '',
        'emergency_fund': '',
        'debt_analysis': '',
        'investment_suggestions': '',
        'budget_plan': '',
        'financial_risks': '',
        'improvement_tips': '',
        'roadmap': ''
    }
    
    # Split text into sections using Markdown headers
    pattern_map = {
        'health_score': r'## Overall Financial Health Score\s*(.*?)(?=\n## |\Z)',
        'spending_analysis': r'## Spending Analysis\s*(.*?)(?=\n## |\Z)',
        'savings_score': r'## Savings Score\s*(.*?)(?=\n## |\Z)',
        'emergency_fund': r'## Emergency Fund Analysis\s*(.*?)(?=\n## |\Z)',
        'debt_analysis': r'## Debt Analysis\s*(.*?)(?=\n## |\Z)',
        'investment_suggestions': r'## Investment Suggestions\s*(.*?)(?=\n## |\Z)',
        'budget_plan': r'## Budget Plan\s*(.*?)(?=\n## |\Z)',
        'financial_risks': r'## Financial Risks\s*(.*?)(?=\n## |\Z)',
        'improvement_tips': r'## Improvement Suggestions\s*(.*?)(?=\n## |\Z)',
        'roadmap': r'## One-Year Financial Roadmap\s*(.*?)(?=\n## |\Z)'
    }
    
    for key, pattern in pattern_map.items():
        match = re.search(pattern, markdown_text, re.DOTALL | re.IGNORECASE)
        if match:
            raw_text = match.group(1).strip()
            sections[key] = markdown_to_html(raw_text)
            # Store raw texts for score extractions
            if key == 'health_score':
                sections['health_score_raw'] = raw_text
            elif key == 'savings_score':
                sections['savings_score_raw'] = raw_text
        else:
            sections[key] = "<p class='report-text'>Analysis pending or not provided in report.</p>"
            if key == 'health_score':
                sections['health_score_raw'] = '70'
            elif key == 'savings_score':
                sections['savings_score_raw'] = '70'
                
    # Extract numerical values
    sections['health_score_num'] = extract_score(sections.get('health_score_raw', ''))
    sections['savings_score_num'] = extract_score(sections.get('savings_score_raw', ''))
    
    return sections

# ----------------- ROUTES -----------------

@app.route('/')
def index():
    return render_template('landing.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        
        if not email or not password:
            flash('Please fill in all fields.', 'danger')
            return render_template('login.html')
            
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not name or not email or not password or not confirm_password:
            flash('Please fill in all fields.', 'danger')
            return render_template('register.html')
            
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
            
        db = get_db()
        existing_user = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if existing_user:
            flash('Email already registered. Please log in.', 'danger')
            return render_template('register.html')
            
        hashed_password = generate_password_hash(password)
        try:
            db.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)', 
                       (name, email, hashed_password))
            db.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.Error as e:
            flash('An error occurred during registration. Please try again.', 'danger')
            
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash('Please log in to access the dashboard.', 'warning')
        return redirect(url_for('login'))
        
    db = get_db()
    user_id = session['user_id']
    
    # Get previous reports
    reports = db.execute('''
        SELECT id, monthly_income, financial_goal, created_at, report 
        FROM financial_details 
        WHERE user_id = ? 
        ORDER BY created_at DESC
    ''', (user_id,)).fetchall()
    
    # Process reports to extract dates and scores for visualization
    processed_reports = []
    latest_report = None
    
    for r in reports:
        # Extract health score for summary display
        raw_report_text = r['report']
        # Extract score
        health_score_match = re.search(r'## Overall Financial Health Score\s*(.*?)(?=\n## |\Z)', raw_report_text, re.DOTALL | re.IGNORECASE)
        score = 70
        if health_score_match:
            score = extract_score(health_score_match.group(1))
            
        report_data = {
            'id': r['id'],
            'monthly_income': r['monthly_income'],
            'financial_goal': r['financial_goal'],
            'created_at': r['created_at'],
            'health_score': score
        }
        processed_reports.append(report_data)
        
    if processed_reports:
        # Get latest report stats for dashboard counters
        latest_db_report = db.execute('''
            SELECT * FROM financial_details WHERE user_id = ? ORDER BY created_at DESC LIMIT 1
        ''', (user_id,)).fetchone()
        if latest_db_report:
            latest_report = latest_db_report
            # Calculate savings rate
            savings_rate = 0
            if latest_report['monthly_income'] > 0:
                savings_rate = round(((latest_report['savings'] + latest_report['investments']) / latest_report['monthly_income']) * 100, 1)
            
            latest_report_parsed = {
                'income': latest_report['monthly_income'],
                'expenses': latest_report['monthly_expenses'],
                'emi': latest_report['emi'],
                'savings': latest_report['savings'],
                'investments': latest_report['investments'],
                'goal': latest_report['financial_goal'],
                'savings_rate': savings_rate,
                'health_score': processed_reports[0]['health_score']
            }
        else:
            latest_report_parsed = None
    else:
        latest_report_parsed = None
        
    return render_template('dashboard.html', reports=processed_reports, latest_stats=latest_report_parsed)

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        flash('Please log in to view your profile.', 'warning')
        return redirect(url_for('login'))
        
    db = get_db()
    user_id = session['user_id']
    user = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not name or not email:
            flash('Name and Email fields are required.', 'danger')
            return render_template('profile.html', user=user)
            
        # Check if email is already taken by another user
        existing = db.execute('SELECT * FROM users WHERE email = ? AND id != ?', (email, user_id)).fetchone()
        if existing:
            flash('This email is already in use.', 'danger')
            return render_template('profile.html', user=user)
            
        try:
            if new_password:
                if new_password != confirm_password:
                    flash('New passwords do not match.', 'danger')
                    return render_template('profile.html', user=user)
                
                hashed_pass = generate_password_hash(new_password)
                db.execute('UPDATE users SET name = ?, email = ?, password = ? WHERE id = ?',
                           (name, email, hashed_pass, user_id))
            else:
                db.execute('UPDATE users SET name = ?, email = ? WHERE id = ?',
                           (name, email, user_id))
            db.commit()
            session['user_name'] = name
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('dashboard'))
        except sqlite3.Error:
            flash('Error updating profile. Please try again.', 'danger')
            
    return render_template('profile.html', user=user)

@app.route('/financial-form')
def financial_form():
    if 'user_id' not in session:
        flash('Please log in to analyze your finances.', 'warning')
        return redirect(url_for('login'))
    return render_template('financial_form.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    if 'user_id' not in session:
        flash('Please log in first.', 'warning')
        return redirect(url_for('login'))
        
    user_id = session['user_id']
    
    # Retrieve form data
    try:
        monthly_income = float(request.form.get('monthly_income', 0))
        monthly_expenses = float(request.form.get('monthly_expenses', 0))
        emi = float(request.form.get('emi', 0))
        savings = float(request.form.get('savings', 0))
        investments = float(request.form.get('investments', 0))
    except ValueError:
        flash('Please enter valid numeric values for financial fields.', 'danger')
        return redirect(url_for('financial_form'))
        
    financial_goal = request.form.get('financial_goal', '').strip()
    additional_notes = request.form.get('additional_notes', '').strip()
    
    if monthly_income < 0 or monthly_expenses < 0 or emi < 0 or savings < 0 or investments < 0:
        flash('Financial values cannot be negative.', 'danger')
        return redirect(url_for('financial_form'))
        
    if not financial_goal:
        flash('Please select a financial goal.', 'danger')
        return redirect(url_for('financial_form'))
        
    # Get API key and model from environment variables
    api_key = os.getenv('GROQ_API_KEY')
    model_name = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
    
    if not api_key:
        flash('Groq API key is not configured. Please check your environment variables.', 'danger')
        return redirect(url_for('financial_form'))
        
    # Construct Groq Prompt
    prompt = f"""You are an experienced Certified Financial Advisor.

Analyze the customer's financial profile.

Customer Information (All figures are in Indian Rupees - INR / ₹)
Monthly Income: {monthly_income}
Monthly Expenses: {monthly_expenses}
Monthly EMI: {emi}
Savings: {savings}
Investments: {investments}
Financial Goal: {financial_goal}
Additional Notes: {additional_notes if additional_notes else 'None'}

Generate a professional financial report in Indian Rupees (INR / ₹).

Return the response in the following format.

## Overall Financial Health Score
Give a score out of 100.

## Spending Analysis
Explain whether spending habits are healthy.

## Savings Score
Give a score out of 100.
Explain why.

## Emergency Fund Analysis
Determine whether emergency savings are sufficient.
Suggest how many months of expenses should be saved.

## Debt Analysis
Analyze EMI burden.
Suggest whether debt is manageable.

## Investment Suggestions
Recommend suitable investment options based on the customer's financial profile.
Keep suggestions educational rather than personalized financial advice.

## Budget Plan
Suggest an improved monthly budget allocation.
Income
Needs
Wants
Savings
Investments
Emergency Fund

## Financial Risks
Mention possible financial risks.

## Improvement Suggestions
Provide five actionable recommendations.

## One-Year Financial Roadmap
Provide a simple month-by-month improvement strategy.

Keep the response professional, encouraging, easy to understand, and write all currency estimates and monetary values in Indian Rupees (₹)."""

    try:
        # Initialize Groq client
        if not Groq:
            raise ImportError("The 'groq' Python package is not installed. Run 'pip install groq' to install it.")
        client = Groq(api_key=api_key)
        
        # Generate analysis
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=4096,
        )
        
        report_content = response.choices[0].message.content
        if not report_content:
            raise ValueError("Received empty response from the AI model.")
            
        # Store in database
        db = get_db()
        cursor = db.execute('''
            INSERT INTO financial_details 
            (user_id, monthly_income, monthly_expenses, emi, savings, investments, financial_goal, additional_notes, report) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, monthly_income, monthly_expenses, emi, savings, investments, financial_goal, additional_notes, report_content))
        db.commit()
        
        new_report_id = cursor.lastrowid
        flash('Financial Health Report generated successfully!', 'success')
        return redirect(url_for('view_report', report_id=new_report_id))
        
    except Exception as e:
        app.logger.error(f"Groq API Error: {str(e)}")
        flash(f'Failed to generate report with Groq: {str(e)}', 'danger')
        return redirect(url_for('financial_form'))

@app.route('/report/<int:report_id>')
def view_report(report_id):
    if 'user_id' not in session:
        flash('Please log in to view reports.', 'warning')
        return redirect(url_for('login'))
        
    user_id = session['user_id']
    db = get_db()
    
    report_row = db.execute('SELECT * FROM financial_details WHERE id = ?', (report_id,)).fetchone()
    
    if not report_row:
        flash('Report not found.', 'danger')
        return redirect(url_for('dashboard'))
        
    if report_row['user_id'] != user_id:
        flash('Access denied. You can only view your own reports.', 'danger')
        return redirect(url_for('dashboard'))
        
    # Parse report markdown sections
    parsed_report = parse_report(report_row['report'])
    
    # Add input details for display context
    parsed_report['id'] = report_row['id']
    parsed_report['monthly_income'] = report_row['monthly_income']
    parsed_report['monthly_expenses'] = report_row['monthly_expenses']
    parsed_report['emi'] = report_row['emi']
    parsed_report['savings'] = report_row['savings']
    parsed_report['investments'] = report_row['investments']
    parsed_report['financial_goal'] = report_row['financial_goal']
    parsed_report['additional_notes'] = report_row['additional_notes']
    parsed_report['created_at'] = report_row['created_at']
    parsed_report['raw_markdown'] = report_row['report'] # For copy to clipboard
    
    return render_template('report.html', report=parsed_report)

@app.route('/report/<int:report_id>/delete', methods=['POST'])
def delete_report(report_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user_id = session['user_id']
    db = get_db()
    
    report_row = db.execute('SELECT * FROM financial_details WHERE id = ?', (report_id,)).fetchone()
    
    if report_row and report_row['user_id'] == user_id:
        db.execute('DELETE FROM financial_details WHERE id = ?', (report_id,))
        db.commit()
        flash('Report deleted successfully.', 'success')
    else:
        flash('Unauthorized or report not found.', 'danger')
        
    return redirect(url_for('dashboard'))
        
@app.route('/calculators')
def calculators():
    if 'user_id' not in session:
        flash('Please log in to access the Goal Planner.', 'warning')
        return redirect(url_for('login'))
        
    user_id = session['user_id']
    db = get_db()
    
    # Get latest financial details to pre-populate calculators
    latest_report = db.execute('''
        SELECT * FROM financial_details 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT 1
    ''', (user_id,)).fetchone()
    
    profile_data = {
        'income': 0,
        'expenses': 0,
        'emi': 0,
        'savings': 0,
        'investments': 0,
        'goal': ''
    }
    
    if latest_report:
        profile_data = {
            'income': latest_report['monthly_income'],
            'expenses': latest_report['monthly_expenses'],
            'emi': latest_report['emi'],
            'savings': latest_report['savings'],
            'investments': latest_report['investments'],
            'goal': latest_report['financial_goal']
        }
        
    return render_template('calculators.html', profile=profile_data)

@app.route('/chat')
def chat_view():
    if 'user_id' not in session:
        flash('Please log in to access the AI Chat.', 'warning')
        return redirect(url_for('login'))
    return render_template('chat.html')

@app.route('/chat/message', methods=['POST'])
def chat_message():
    if 'user_id' not in session:
        return {'status': 'error', 'message': 'Unauthorized'}, 401
        
    user_id = session['user_id']
    user_name = session.get('user_name', 'User')
    user_msg = request.json.get('message', '').strip()
    
    if not user_msg:
        return {'status': 'error', 'message': 'Empty message'}, 400
        
    db = get_db()
    # Get latest report for context
    latest_report = db.execute('''
        SELECT * FROM financial_details 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT 1
    ''', (user_id,)).fetchone()
    
    # Get API key and model
    api_key = os.getenv('GROQ_API_KEY')
    model_name = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
    
    if not api_key:
        return {'status': 'error', 'message': 'Groq API key not configured.'}, 500
        
    if not Groq:
        return {'status': 'error', 'message': 'Groq library is not available.'}, 500
        
    # Construct context instructions
    context_prompt = f"You are FinBot, a friendly and expert AI Financial Assistant. You are conversing with {user_name}.\n"
    if latest_report:
        context_prompt += f"""Here is the user's active financial profile:
- Monthly Income: ₹{latest_report['monthly_income']}
- Monthly Expenses: ₹{latest_report['monthly_expenses']}
- Monthly EMIs: ₹{latest_report['emi']}
- Savings: ₹{latest_report['savings']}
- Investments: ₹{latest_report['investments']}
- Financial Goal: {latest_report['financial_goal']}
- Additional notes: {latest_report['additional_notes'] if latest_report['additional_notes'] else 'None'}
"""
    else:
        context_prompt += "The user has not entered a financial profile yet. Ask them friendly questions to learn about their goals, income, and expenses if relevant.\n"
        
    context_prompt += "\nGive short, professional, encouraging answers. Always write monetary amounts in Indian Rupees (₹). Keep formatting clean with brief bullet points or paragraphs.\n"
    
    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": context_prompt},
                {"role": "user", "content": user_msg}
            ],
            temperature=0.7,
            max_tokens=1024
        )
        ai_reply = response.choices[0].message.content
        return {'status': 'success', 'reply': ai_reply}
    except Exception as e:
        app.logger.error(f"Chat API Error: {str(e)}")
        return {'status': 'error', 'message': f"Error calling Groq API: {str(e)}"}, 500

# Run database setup on startup
init_db()

if __name__ == '__main__':
    # Make sure database is initialized
    init_db()
    app.run(host='127.0.0.1', port=5001, debug=False)
