
import streamlit as st
import mysql.connector
import pandas as pd
from datetime import date, timedelta

# ----------------------------------
# PAGE CONFIGURATION
# ----------------------------------

st.set_page_config(
    page_title="Library Management System",
    page_icon="📚",
    layout="wide"
)

st.title("📚 Library Management System")
st.caption("Python + Streamlit + MySQL")

# ----------------------------------
# DATABASE CONNECTION
# ----------------------------------

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "12345",
    "database": "library_db",
    "port": 3306
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def read_data(query, params=None):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())
        result = cursor.fetchall()
        cursor.close()
        return pd.DataFrame(result)
    finally:
        conn.close()


def execute_query(query, params=None):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query, params or ())
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


# ----------------------------------
# CHECK DATABASE
# ----------------------------------

try:
    connection = get_connection()
    connection.close()
except mysql.connector.Error as e:
    st.error(f"MySQL connection failed: {e}")
    st.stop()


# ----------------------------------
# SIDEBAR MENU
# ----------------------------------

st.sidebar.title("📚 Library Menu")

menu = st.sidebar.radio(
    "Select Option",
    [
        "Dashboard",
        "Add Book",
        "View Books",
        "Update Book",
        "Delete Book",
        "Add Student",
        "View Students",
        "Issue Book",
        "Return Book",
        "Issue History"
    ]
)


# ----------------------------------
# DASHBOARD
# ----------------------------------

if menu == "Dashboard":

    st.subheader("Library Dashboard")

    data = read_data("""
        SELECT
        (SELECT COUNT(*) FROM books) AS titles,
        (SELECT COALESCE(SUM(quantity),0) FROM books) AS copies,
        (SELECT COALESCE(SUM(available),0) FROM books) AS available,
        (SELECT COUNT(*) FROM students) AS students,
        (SELECT COUNT(*) FROM issue_records
         WHERE status='Issued') AS issued
    """)

    d = data.iloc[0]

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Book Titles", int(d["titles"]))
    c2.metric("Total Copies", int(d["copies"]))
    c3.metric("Available", int(d["available"]))
    c4.metric("Students", int(d["students"]))
    c5.metric("Issued", int(d["issued"]))

    st.divider()

    st.subheader("Recent Issue Records")

    history = read_data("""
        SELECT
            i.issue_id,
            b.title AS Book,
            s.name AS Student,
            i.issue_date,
            i.due_date,
            i.status
        FROM issue_records i
        JOIN books b ON i.book_id=b.book_id
        JOIN students s ON i.student_id=s.student_id
        ORDER BY i.issue_id DESC
        LIMIT 10
    """)

    st.dataframe(history, use_container_width=True)


# ----------------------------------
# ADD BOOK
# ----------------------------------

elif menu == "Add Book":

    st.subheader("➕ Add New Book")

    with st.form("add_book"):

        isbn = st.text_input("ISBN")
        title = st.text_input("Book Title")
        author = st.text_input("Author")

        category = st.selectbox(
            "Category",
            ["Programming", "Technology", "Science",
             "Education", "History", "Fiction", "Other"]
        )

        quantity = st.number_input(
            "Quantity", min_value=1, step=1
        )

        submit = st.form_submit_button("Add Book")

        if submit:

            if not title.strip() or not author.strip():
                st.error("Enter book title and author.")

            else:
                try:
                    execute_query("""
                        INSERT INTO books
                        (isbn,title,author,category,quantity,available)
                        VALUES (%s,%s,%s,%s,%s,%s)
                    """, (
                        isbn.strip() or None,
                        title.strip(),
                        author.strip(),
                        category,
                        quantity,
                        quantity
                    ))

                    st.success("Book added successfully!")

                except mysql.connector.Error as e:
                    st.error(f"Error: {e}")


# ----------------------------------
# VIEW BOOKS
# ----------------------------------

elif menu == "View Books":

    st.subheader("📚 All Books")

    keyword = st.text_input("Search Book")

    books = read_data("""
        SELECT * FROM books
        WHERE title LIKE %s OR author LIKE %s
        ORDER BY book_id DESC
    """, (f"%{keyword}%", f"%{keyword}%"))

    st.dataframe(
        books,
        use_container_width=True,
        hide_index=True
    )


# ----------------------------------
# UPDATE BOOK
# ----------------------------------

elif menu == "Update Book":

    st.subheader("✏️ Update Book")

    books = read_data("""
        SELECT book_id,title,author,category
        FROM books ORDER BY book_id
    """)

    if not books.empty:

        book_id = st.selectbox(
            "Select Book",
            books["book_id"].tolist()
        )

        selected = books[books["book_id"] == book_id].iloc[0]

        with st.form("update_book"):

            title = st.text_input(
                "Book Title", value=selected["title"]
            )

            author = st.text_input(
                "Author", value=selected["author"]
            )

            category = st.text_input(
                "Category", value=selected["category"] or ""
            )

            submit = st.form_submit_button("Update Book")

            if submit:
                try:
                    execute_query("""
                        UPDATE books
                        SET title=%s, author=%s, category=%s
                        WHERE book_id=%s
                    """, (title, author, category, book_id))

                    st.success("Book updated successfully!")
                    st.rerun()

                except mysql.connector.Error as e:
                    st.error(str(e))

    else:
        st.info("No books available.")


# ----------------------------------
# DELETE BOOK
# ----------------------------------

elif menu == "Delete Book":

    st.subheader("🗑️ Delete Book")

    books = read_data("""
        SELECT book_id,title FROM books
        ORDER BY title
    """)

    if not books.empty:

        book_id = st.selectbox(
            "Select Book",
            books["book_id"].tolist(),
            format_func=lambda x:
                f"{x} - {books.loc[books.book_id == x, 'title'].iloc[0]}"
        )

        if st.button("Delete Selected Book"):

            try:
                execute_query(
                    "DELETE FROM books WHERE book_id=%s",
                    (book_id,)
                )

                st.success("Book deleted successfully!")
                st.rerun()

            except mysql.connector.Error:
                st.error(
                    "Cannot delete a book with existing issue history."
                )

    else:
        st.info("No books available.")


# ----------------------------------
# ADD STUDENT
# ----------------------------------

elif menu == "Add Student":

    st.subheader("👨‍🎓 Register Student")

    with st.form("add_student"):

        name = st.text_input("Student Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone Number")

        submit = st.form_submit_button("Register Student")

        if submit:

            if not name.strip() or not email.strip():
                st.error("Name and email are required.")

            else:
                try:
                    execute_query("""
                        INSERT INTO students(name,email,phone)
                        VALUES(%s,%s,%s)
                    """, (name.strip(), email.strip(), phone.strip()))

                    st.success("Student registered successfully!")

                except mysql.connector.Error as e:
                    st.error(f"Error: {e}")


# ----------------------------------
# VIEW STUDENTS
# ----------------------------------

elif menu == "View Students":

    st.subheader("👥 All Students")

    students = read_data("""
        SELECT * FROM students
        ORDER BY student_id DESC
    """)

    st.dataframe(
        students,
        use_container_width=True,
        hide_index=True
    )


# ----------------------------------
# ISSUE BOOK
# ----------------------------------

elif menu == "Issue Book":

    st.subheader("📤 Issue Book")

    books = read_data("""
        SELECT book_id,title,available
        FROM books
        WHERE available > 0
    """)

    students = read_data("""
        SELECT student_id,name
        FROM students
    """)

    if books.empty:
        st.warning("No books available.")

    elif students.empty:
        st.warning("Please register a student first.")

    else:

        with st.form("issue_book"):

            book_id = st.selectbox(
                "Select Book",
                books["book_id"].tolist(),
                format_func=lambda x:
                    f"{books.loc[books.book_id == x, 'title'].iloc[0]} "
                    f"(Available: {books.loc[books.book_id == x, 'available'].iloc[0]})"
            )

            student_id = st.selectbox(
                "Select Student",
                students["student_id"].tolist(),
                format_func=lambda x:
                    students.loc[students.student_id == x, 'name'].iloc[0]
            )

            days = st.number_input(
                "Loan Period (Days)",
                min_value=1,
                max_value=90,
                value=14
            )

            submit = st.form_submit_button("Issue Book")

            if submit:

                conn = get_connection()
                cursor = conn.cursor()

                try:
                    conn.start_transaction()

                    cursor.execute("""
                        SELECT available FROM books
                        WHERE book_id=%s FOR UPDATE
                    """, (book_id,))

                    result = cursor.fetchone()

                    if result is None or result[0] <= 0:
                        raise ValueError("Book is unavailable.")

                    issue_date = date.today()
                    due_date = issue_date + timedelta(days=int(days))

                    cursor.execute("""
                        INSERT INTO issue_records
                        (book_id,student_id,issue_date,due_date,status)
                        VALUES(%s,%s,%s,%s,'Issued')
                    """, (
                        book_id,
                        student_id,
                        issue_date,
                        due_date
                    ))

                    cursor.execute("""
                        UPDATE books
                        SET available=available-1
                        WHERE book_id=%s
                    """, (book_id,))

                    conn.commit()

                    st.success("Book issued successfully!")
                    st.info(f"Return by: {due_date}")

                except (mysql.connector.Error, ValueError) as e:
                    conn.rollback()
                    st.error(str(e))

                finally:
                    cursor.close()
                    conn.close()


# ----------------------------------
# RETURN BOOK
# ----------------------------------

elif menu == "Return Book":

    st.subheader("📥 Return Book")

    issued = read_data("""
        SELECT
            i.issue_id,
            b.title,
            s.name,
            i.due_date
        FROM issue_records i
        JOIN books b ON i.book_id=b.book_id
        JOIN students s ON i.student_id=s.student_id
        WHERE i.status='Issued'
    """)

    if not issued.empty:

        issue_id = st.selectbox(
            "Select Issued Book",
            issued["issue_id"].tolist(),
            format_func=lambda x:
                f"ID {x} - "
                f"{issued.loc[issued.issue_id == x, 'title'].iloc[0]} - "
                f"{issued.loc[issued.issue_id == x, 'name'].iloc[0]}"
        )

        if st.button("Return Book"):

            conn = get_connection()
            cursor = conn.cursor()

            try:
                conn.start_transaction()

                cursor.execute("""
                    SELECT book_id,due_date
                    FROM issue_records
                    WHERE issue_id=%s AND status='Issued'
                    FOR UPDATE
                """, (issue_id,))

                result = cursor.fetchone()

                if result is None:
                    raise ValueError("Book already returned.")

                book_id, due_date = result

                cursor.execute("""
                    UPDATE issue_records
                    SET status='Returned',return_date=%s
                    WHERE issue_id=%s
                """, (date.today(), issue_id))

                cursor.execute("""
                    UPDATE books
                    SET available=available+1
                    WHERE book_id=%s
                """, (book_id,))

                conn.commit()

                late_days = max((date.today()-due_date).days, 0)
                fine = late_days * 5

                st.success("Book returned successfully!")
                st.write("Late Days:", late_days)
                st.write("Fine Amount: ₹", fine)

                st.rerun()

            except (mysql.connector.Error, ValueError) as e:
                conn.rollback()
                st.error(str(e))

            finally:
                cursor.close()
                conn.close()

    else:
        st.info("No issued books available for return.")


# ----------------------------------
# ISSUE HISTORY
# ----------------------------------

elif menu == "Issue History":

    st.subheader("📋 Issue and Return History")

    history = read_data("""
        SELECT
            i.issue_id,
            b.title AS Book,
            s.name AS Student,
            i.issue_date,
            i.due_date,
            i.return_date,
            i.status
        FROM issue_records i
        JOIN books b ON i.book_id=b.book_id
        JOIN students s ON i.student_id=s.student_id
        ORDER BY i.issue_id DESC
    """)

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )

    if not history.empty:

        st.download_button(
            "Download History CSV",
            data=history.to_csv(index=False).encode("utf-8"),
            file_name="library_history.csv",
            mime="text/csv"
        )


# ----------------------------------
# FOOTER
# ----------------------------------

st.sidebar.divider()
st.sidebar.caption("Library Management System")
st.sidebar.caption("Developed using Python and MySQL")
