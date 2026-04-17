# Smart Attendance System: Full Project Architecture

This document outlines the complete architecture of the Smart Attendance System, explaining how the project is vertically divided into 4 core developmental areas. Every section includes a plain-English analogy for general understanding, followed by a deeply technical explanation of the actual code implementation.

---

## 🎨 Part 1: Frontend & User Interface (UI/UX)
**The Analogy:** The storefront and dashboard. It handles everything the user clicks on and securely manages the webcam.

### 📖 Plain English Explanation
This part creates the skeleton (HTML), the paint (CSS), and the actions (JavaScript) of the website. Because modern web browsers are very strict about privacy, the most complex job here is secretly asking the browser for permission to turn on the camera, taking pictures twice a second, and sending them to the backend without freezing the webpage.

### ⚙️ Complex Code Execution (Technical Details)
*   **Tech Stack:** HTML5, CSS3 Variables, JavaScript (Fetch API, MediaDevices API), Jinja2.
*   **Dynamic Rendering (`templates/`):** Instead of static HTML, the system relies heavily on Flask's **Jinja2** templating engine. Pages like `attendance/live.html` inherit from `base.html` and use `{% for %}` loops to dynamically render database query results (like the Low Attendance Alert tables) directly on the server side.
*   **Hardware Access (`static/js/camera.js`):** The Javascript uses `navigator.mediaDevices.getUserMedia({ video: true })` to access the local webcam. It continuously draws the video stream onto a hidden HTML5 `<canvas>` element. Using `.toDataURL('image/jpeg')`, it converts the raw frames into Base64-encoded strings and transmits them to the Python backend via asynchronous AJAX/Fetch POST requests at a controlled FPS (frames per second) to prevent server overload.

---

## 🧠 Part 2: Backend Architecture & Core Routing
**The Analogy:** The manager of the restaurant. It verifies passwords, restricts access, and directs traffic between the camera and the database.

### 📖 Plain English Explanation
When you click a button or send a photo from the camera, it goes to the Backend. The backend is the central switchboard written in Python. It verifies that only logged-in teachers can see attendance records, hashes passwords so hackers can't read them, and creates emergency QR codes if the camera breaks.

### ⚙️ Complex Code Execution (Technical Details)
*   **Tech Stack:** Python, Flask, Flask-Session, Werkzeug, Bcrypt.
*   **App Factory & Blueprints (`main.py` & `app/`):** The application is built using the Flask App Factory pattern (`create_app()`). To ensure scalability, routes are divided into modular **Blueprints** (e.g., `auth_bp`, `students_bp`, `reports_bp`).
*   **Security Authentication (`app/auth/routes.py`):** The `bcrypt` library generates cryptographic salts and hashes for teacher passwords. A custom `@login_required` decorator wraps sensitive routes, enforcing secure, server-side session cookies.
*   **QR Token Generation (`app/qr/routes.py`):** The system uses JSON Web Tokens (JWT) or `itsdangerous` standard URL signatures combined with the `qrcode` library to generate time-expiring, cryptographically signed PNG images for backup attendance marking.

---

## 👁️ Part 3: Face Recognition & Liveness Detection (AI/ML)
**The Analogy:** The security guard with a photographic memory measuring your face and making sure you blink to prevent picture fraud.

### 📖 Plain English Explanation
This is the machine learning engine. It doesn't save photos; it calculates the distance between your eyes and nose to create a mathematical map. When the camera sees you in class, it compares your live math map to the saved one to mark you present. To stop students from holding up printed photos, it watches your eyelids and forces you to blink.

### ⚙️ Complex Code Execution (Technical Details)
*   **Tech Stack:** OpenCV (`cv2`), Dlib, `face_recognition`, NumPy.
*   **Model Training & Encodings (`face_engine/trainer.py`):** When registering a student, 30 frames are captured. The trainer uses a HOG (Histogram of Oriented Gradients) face detector to isolate the face, then passes it through a pre-trained ResNet neural network to extract a `128-dimensional` floating-point array (encoding). These arrays are serialized into an `encodings.pkl` file using Python's `pickle`.
*   **Facial Recognition (`face_engine/recognizer.py`):** The backend decodes the Base64 images from Javascript back into NumPy arrays. It extracts the live 128-d encoding and calculates the Euclidean distance between the live frame and all saved encodings. A distance below the `0.45` threshold indicates a positive match.
*   **Anti-Spoofing algorithm (`face_engine/liveness.py`):** To prevent 2D photo spoofing, the engine utilizes Dlib's `shape_predictor_68_face_landmarks.dat`. It isolates the 6 specific landmark coordinates around each eye. It calculates the **Eye Aspect Ratio (EAR)** using Euclidean geometry. If the EAR drops below a critical threshold (`0.25`) for exactly 1-2 consecutive frames and then rises, the system logs a valid human blink.

---

## 🗄️ Part 4: Database Management & Automated Alerts
**The Analogy:** The strictly organized locking filing cabinet and the automated mailman who sends warning letters.

### 📖 Plain English Explanation
The system needs to permanently save roll numbers, names, and attendance logs. It uses a highly secure digital sheet (SQLite). Furthermore, an automated script runs in the background calculating attendance percentages; if anyone is below 75%, it automatically logs into Gmail and emails them.

### ⚙️ Complex Code Execution (Technical Details)
*   **Tech Stack:** SQLite3, SQL, Python `smtplib`, Pandas.
*   **Relational Schema (`database/schema.sql`):** The database is strictly normalized. It utilizes robust Foreign Key constraints (e.g., `student_id REFERENCES students(student_id) ON DELETE CASCADE`) to ensure referential integrity.
*   **Query Safety (`database/db.py`):** Implements wrapper functions for `sqlite3.connect()`. All database transactions use parameterized queries (via `?` placeholders) rather than string concatenation, providing 100% immunity against SQL Injection (SQLi) attacks.
*   **Automated Email Pipelines (`alerts/email_alerts.py`):** A backend script performs complex SQL aggregations to calculate `(Present_Classes / Total_Classes * 100)` grouped by `student_id` and `subject_id`. For results `< 75%`, the system generates dynamic MIME Multipart HTML emails via `smtplib` and dispatches them asynchronously over TLS (port 587) using an injected Google App Password from the `.env` configuration.
