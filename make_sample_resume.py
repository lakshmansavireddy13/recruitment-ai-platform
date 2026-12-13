import pymupdf

LINES = """PRIYA SHARMA
Hyderabad, India | priya.sharma@example.com | +91 98765 43210

SUMMARY
Fresher Python developer with hands-on experience building REST APIs.

EDUCATION
B.Tech in Information Technology, Sample Institute of Technology, 2025
CGPA: 8.4

SKILLS
Python, Flask, MySQL, SQL, HTML, CSS, JavaScript, Bootstrap, Git, REST API, Pandas, NumPy

EXPERIENCE
Python Intern, Demo Tech Pvt Ltd (Jan 2025 - Jun 2025)
- Built REST API endpoints using Flask and MySQL
- Used Git for version control and wrote clean, documented code

PROJECTS
Student Management System - Flask, MySQL, Bootstrap
Sales Dashboard - Python, Pandas, NumPy
"""

doc = pymupdf.open()
page = doc.new_page()
page.insert_text((60, 70), LINES, fontsize=10)
doc.save("sample_resume.pdf")
doc.close()
print("Created sample_resume.pdf")