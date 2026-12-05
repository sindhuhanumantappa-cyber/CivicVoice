# Digital Suggestion Box for Local Governance

A beginner-friendly Flask + SQLite academic prototype. Citizens can register, log in, submit complaints, and track their status. An administrator can view complaints and update their status.

## 1. Requirements
- Python 3.10 or newer
- VS Code (recommended)
- Internet connection only for installing Flask

## 2. Open the project
Extract this ZIP file. In VS Code choose **File → Open Folder** and select `Digital_Suggestion_Box`.

## 3. Create a virtual environment (Windows PowerShell)
```powershell
py -m venv .venv
```
If `py` is not recognized, use your installed Python executable, for example:
```powershell
& "C:\Path\To\Python\python.exe" -m venv .venv
```

## 4. Install Flask
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 5. Run the website
```powershell
.\.venv\Scripts\python.exe app.py
```
Open this address on your laptop:
`http://127.0.0.1:5000`

Keep the terminal open while using the website. Press `Ctrl+C` to stop the server.

## Demo administrator login
- Email: `admin@example.com`
- Password: `Admin123!`

This is a demonstration account configured in `app.py`. Change it and add stronger security before any real deployment.

## Phone testing on the same hotspot/Wi-Fi
The app listens on `0.0.0.0`. Connect the phone and laptop to the same network, find the laptop's IPv4 address using `ipconfig`, then open `http://LAPTOP-IP:5000` on the phone. Some phone hotspot settings or Windows firewall rules may block device-to-device connections. Never expose this development server directly to the public internet.

## Important
This is an academic prototype. It is not connected to government departments and does not send complaints to officials. SQLite data is stored in `suggestions.db` in the project folder.


## PDF complaint reports
After signing in as the administrator, open the Admin dashboard and use the PDF Reports section to download all complaints or separate reports for Submitted, Under Review, In Progress, and Resolved complaints. Install the added dependency with `python -m pip install -r requirements.txt`.


## Complaint image uploads
Citizens can optionally attach one problem photo when submitting a complaint. Accepted formats are JPG, JPEG, PNG and WEBP, up to 5 MB. Images are stored in the `uploads` folder and the database stores the generated image filename. Existing databases are migrated automatically when the app starts. Back up both `suggestions.db` and the `uploads` folder to preserve complaint records and their photos.
