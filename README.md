# 🎓 SmartAttend — Smart Attendance System

This is a complete **Smart Attendance System** that automatically marks student attendance using face recognition through a webcam. It also includes a real-time dashboard, QR code backup attendance, and email alerts!

---

## 🛠️ Step-by-Step Setup Guide (For Beginners)

Don't worry if you've never used code before! Just follow these exact steps to get the system running on your computer.

### Step 1: Install Required Software
Before you start, you need to install a few tools on your computer.
1. **Python**: Download and install [Python 3.9 or higher](https://www.python.org/downloads/). 
   * **IMPORTANT**: When installing Python, make sure to check the box that says **"Add python.exe to PATH"** at the very bottom of the installer window before clicking "Install Now".
2. **Git**: Download and install [Git for Windows](https://git-scm.com/download/win). This is required to download the code from GitHub and push your own updates.
3. **C++ Build Tools (Required for Dlib)**: If you are using a newer version of Python, you might need to install these to handle the face recognition library:
   * Download the [Visual Studio Community Installer](https://visualstudio.microsoft.com/downloads/).
   * Run it and select **"Desktop development with C++"**.
   * On the right side, ensure **"MSVC v14x - VS 20xx C++ x64/x86 build tools"** and **"Windows 10/11 SDK"** are checked.
4. **CMake**: Download and install [CMake](https://cmake.org/download/). During installation, select **"Add CMake to the system PATH for all users"**.

### Step 2: Open Terminal/Command Prompt
We will use a black window called the "Terminal" or "Command Prompt" to run the system.
1. Press the `Windows Key` on your keyboard.
2. Type `cmd` and press `Enter`. A black Command Prompt window will open.

### Step 3: Go to the Project Folder
In the black window, you need to tell your computer to go to the folder where this project is saved.
Type the following exactly and press Enter:
```cmd
cd "d:\Minor Project"
```

### Step 4: Install the Required Packages
This project needs some extra "helper tools" (packages) to work. 
In the same black window, copy and paste this command and press Enter:
```cmd
pip install -r requirements.txt
```
*(Wait a few minutes for it to download and install everything. It might show some scrolling text—this is completely normal!)*

> **⚠️ Windows Note: If "pip install -r requirements.txt" fails:**
> The `dlib` library (used for face recognition) is tricky on Windows. If you see errors about "CMake" or "C++ Build Tools", follow these steps:
> 1. Try the pre-built wheel (easiest):
>    ```cmd
>    pip install dlib==19.24.2 --find-links https://github.com/z-mahmud22/Dlib_Windows_Python3.x
>    ```
> 2. If that still fails, make sure you installed **CMake** and **Visual Studio Build Tools** (see Step 1). 

### Step 5: Start the System
Now you are ready to start the attendance system!
Run this command in the black window:
```cmd
python main.py
```

### Step 6: Open the Website
Once the system starts, it will say `Running on http://127.0.0.1:5000`.
1. Open your web browser (like Chrome, Edge, or Safari).
2. Go to this address: **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

**Congratulations!** 🎉 You should now see the Login page.

---

## 👨‍💻 For Developers (Running from GitHub)
If you download or clone this project from GitHub, follow these 3 quick steps to set it up:

**Step 1: Set up Email Configuration**
Create a new file named `.env` in the project folder and paste this code inside:
```env
MAIL_USERNAME=your_gmail_address@gmail.com
MAIL_PASSWORD=your_16_letter_app_password
```
*(Note: To send attendance alerts, you must use a [Gmail App Password](https://myaccount.google.com/apppasswords), not your normal password).*

**Step 2: Generate the Test Database**
Because student data isn't uploaded to GitHub, you need to create a fresh database with sample users:
```cmd
python database/seed.py
```

**Step 3: Start the Application**
```cmd
python main.py
```

---

## 🧪 How to Use the System

### 1. Login
The database already has some sample accounts created for testing. Log in as an Admin:
- **Email:** `admin@college.edu`
- **Password:** `admin123`

### 2. Teacher Logins (Department Specific)
Each department is managed by a different teacher. Use these for testing:

| Department | Teacher Name | Email | Password |
|------------|--------------|-------|----------|
| **CST** | Dr. Priya Sharma | `priya@college.edu` | `teacher123` |
| **EIC** | Prof. Arjun Mehta | `arjun@college.edu` | `teacher123` |
| **ME** | Priti Das | `pritidas@college.edu` | `teacher123` |
| **Civil** | Souvik Sarkar | `souvik@college.edu` | `teacher123` |
| **FPT** | Dr. S. Roy | `sroy@college.edu` | `teacher123` |

### 3. Register a New Student
1. Click on **Students** in the left menu.
2. Click **Register Student**.
3. Fill out their details (Name, Roll Number). Ensure you check the consent box.
4. Click **Register & Proceed to Face Capture**.

### Step 3: Capture Face Photos
The system needs to "learn" what the student looks like. You will need to take 30 quick photos.
1. After registering a student, you will be taken to the **Face Capture** page.
2. Click **1. Enable Camera** and allow your browser to use the webcam.
3. Click **2. Start Capture**. Look straight at the camera while it quickly takes 30 photos.

### Step 4: Train the System (Tell it to Learn)
1. Once 30 photos are captured, a new button will appear. Click **3. Train Face Model**.
2. The system will process the images and save them securely!
*(Alternatively, you can just click the "Train Encoding" button on the Students list page).*

### 5. Take Live Attendance!
1. Click **Sessions** on the left menu.
2. Create a new class session (give it a name, time, and room).
3. Click the **▶ Live Attendance** button on that session.
4. Click **Start Camera**.
5. When a registered student looks at the camera and **blinks twice**, the system will automatically mark them as "Present"!

### 6. QR Code Backup
If the camera isn't working, click **QR Code** on the session. Students can scan it with their phone camera and enter their details to mark attendance.

### 7. Reports
Click **Reports** on the left menu to view, filter, and download the attendance history as an Excel file or CSV.

---

## 🔒 Security & Privacy (For Admins)
- **Passwords:** All passwords are encrypted safely.
- **Biometric Data:** Admins have a button to permanently delete student facial data from the server.
- **Audit Log:** If a teacher manually changes an attendance record (e.g., from Absent to Present), it is recorded in the **Audit Log** under Reports.

---

## 🐛 Help! It's Not Working (Troubleshooting)

**"Camera not detected"**
* Make sure no other app (like Zoom or Teams) is currently using your webcam.

**"No face encodings found" or "It says Unknown"**
* Have you trained the system? Make sure to run the `trainer.py` step (Step 4) after taking new photos.

**I forgot the test logins**
* **Admin**: `admin@college.edu` / `admin123`
* **CST Teacher**: `priya@college.edu` / `teacher123`
* **EIC Teacher**: `arjun@college.edu` / `teacher123`
* **ME Teacher**: `pritidas@college.edu` / `teacher123`
* **Civil Teacher**: `souvik@college.edu` / `teacher123`
* **FPT Teacher**: `sroy@college.edu` / `teacher123`
