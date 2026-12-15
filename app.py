from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'my-board-secret-key'

# 1. 데이터베이스 연결
def get_db_connection():
    conn = sqlite3.connect('board.db')
    conn.row_factory = sqlite3.Row
    return conn

# 2. 데이터베이스 및 테이블 생성
def init_db():
    conn = get_db_connection()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            author TEXT NOT NULL,
            views INTEGER DEFAULT 0
        )
    ''')

    conn.commit()
    conn.close()

# 3. 첫 화면
@app.route('/')
def home():
    if 'username' in session:
        return redirect(url_for('board'))

    return redirect(url_for('login'))

# 4. 회원가입
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        password2 = request.form['password2']

        if not username or not password:
            flash('아이디와 비밀번호를 입력해 주세요.')
            return redirect(url_for('register'))

        if password != password2:
            flash('비밀번호가 일치하지 않습니다.')
            return redirect(url_for('register'))

        conn = get_db_connection()

        try:
            hashed_password = generate_password_hash(password)

            conn.execute(
                'INSERT INTO users (username, password) VALUES (?, ?)',
                (username, hashed_password)
            )

            conn.commit()
            flash('회원가입이 완료되었습니다. 로그인해 주세요!')
            return redirect(url_for('login'))

        except sqlite3.IntegrityError:
            flash('이미 사용 중인 아이디입니다.')
            return redirect(url_for('register'))

        finally:
            conn.close()

    return render_template('register.html')

# 5. 로그인
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('board'))

    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        conn = get_db_connection()

        user = conn.execute(
            'SELECT * FROM users WHERE username = ?',
            (username,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user['password'], password):
            session.clear()
            session['username'] = user['username']

            flash('로그인되었습니다!')
            return redirect(url_for('board'))

        flash('아이디 또는 비밀번호가 올바르지 않습니다.')
        return redirect(url_for('login'))

    return render_template('login.html')

# 6. 로그아웃
@app.route('/logout')
def logout():
    session.clear()
    flash('로그아웃되었습니다.')
    return redirect(url_for('login'))

# 7. 게시글 목록
@app.route('/board')
def board():
    if 'username' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    conn = get_db_connection()

    keyword = request.args.get('keyword', '')

    posts = conn.execute(
    'SELECT * FROM posts WHERE title LIKE ? ORDER BY id DESC',
    ('%' + keyword + '%',)
).fetchall()

    conn.close()

    return render_template('board.html', posts=posts)

# 8. 게시글 작성
@app.route('/write', methods=['GET', 'POST'])
def write():
    if 'username' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form['title'].strip()
        content = request.form['content'].strip()
        author = session['username']

        if not title or not content:
            flash('제목과 내용을 모두 입력해 주세요.')
            return redirect(url_for('write'))

        conn = get_db_connection()

        conn.execute(
            'INSERT INTO posts (title, content, author) VALUES (?, ?, ?)',
            (title, content, author)
        )

        conn.commit()
        conn.close()

        flash('게시글이 작성되었습니다!')
        return redirect(url_for('board'))

    return render_template('write.html')

# 9. 게시글 상세보기
@app.route('/view/<int:post_id>')
def view(post_id):
    if 'username' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    conn = get_db_connection()

    post = conn.execute(
        'SELECT * FROM posts WHERE id = ?',
        (post_id,)
    ).fetchone()

    if post is None:
        conn.close()
        flash('게시글을 찾을 수 없습니다.')
        return redirect(url_for('board'))

    # 작성자가 아닌 경우에만 조회수 증가
    if post['author'] != session['username']:
        conn.execute(
            'UPDATE posts SET views = views + 1 WHERE id = ?',
            (post_id,)
        )
        conn.commit()

        views = post['views'] + 1
    else:
        views = post['views']

    conn.close()

    return render_template('view.html', post=post, views=views)

# 10. 게시글 수정
@app.route('/edit/<int:post_id>', methods=['GET', 'POST'])
def edit(post_id):
    if 'username' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    conn = get_db_connection()

    post = conn.execute(
        'SELECT * FROM posts WHERE id = ?',
        (post_id,)
    ).fetchone()

    if post is None:
        conn.close()
        flash('게시글을 찾을 수 없습니다.')
        return redirect(url_for('board'))

    # 작성자 확인
    if post['author'] != session['username']:
        conn.close()
        flash('작성자만 수정할 수 있습니다.')
        return redirect(url_for('board'))

    if request.method == 'POST':
        title = request.form['title'].strip()
        content = request.form['content'].strip()

        if not title or not content:
            conn.close()
            flash('제목과 내용을 모두 입력해 주세요.')
            return redirect(url_for('edit', post_id=post_id))

        conn.execute(
            'UPDATE posts SET title = ?, content = ? WHERE id = ?',
            (title, content, post_id)
        )

        conn.commit()
        conn.close()

        flash('게시글이 수정되었습니다!')
        return redirect(url_for('board'))

    conn.close()

    return render_template('edit.html', post=post)

# 11. 게시글 삭제
@app.route('/delete/<int:post_id>', methods=['POST'])
def delete(post_id):
    if 'username' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    conn = get_db_connection()

    post = conn.execute(
        'SELECT * FROM posts WHERE id = ?',
        (post_id,)
    ).fetchone()

    if post is None:
        conn.close()
        flash('게시글을 찾을 수 없습니다.')
        return redirect(url_for('board'))

    # 작성자 확인
    if post['author'] != session['username']:
        conn.close()
        flash('작성자만 삭제할 수 있습니다.')
        return redirect(url_for('board'))

    conn.execute(
        'DELETE FROM posts WHERE id = ?',
        (post_id,)
    )

    conn.commit()
    conn.close()

    flash('게시글이 삭제되었습니다!')
    return redirect(url_for('board'))

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)