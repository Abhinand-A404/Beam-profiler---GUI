# Thorlabs-CCD-GUI

A modular **PyQt5 GUI** for controlling Thorlabs CCD cameras (uc480).
Features include live view, ROI (Region of Interest) selection, Gaussian fitting of intensity profiles, and data saving utilities.

---

## ✨ Features

* 🎛 **Camera Controls**: Adjust exposure, gain, and gamma
* 🎥 **Live & Paused Modes**: Switch between continuous streaming and frozen frames
* 🟩 **ROI Selection**: Interactive region-of-interest for analysis
* 📊 **Gaussian Fitting**: Apply Gaussian fit to horizontal and vertical beam profiles
* 💾 **Data Saving**: Export captured frames and profile data as `.png` and `.txt`

---

## 🛠 Requirements

* Python **3.9+**
* Thorlabs **DCU224C drivers & SDK** installed
* Thorlabs DLL: `uc480_64.dll`

---

## ⚙️ Setup

### 1. Clone the repository

```bash
git clone https://github.com/Abhinand-A404/Beam-profiler---GUI.git
cd Beam-profiler---GUI
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
# On Linux / macOS
source venv/bin/activate
# On Windows
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Place the Thorlabs DLL

Copy `uc480_64.dll` into:

```
dcucam/drivers/uc480_64.dll
```

### 5. Run the GUI

```bash
python -m dcucam.main
```

---

## 🖼 GUI Layout

* **Left panel** → Camera controls (exposure, gain, gamma, ROI, save options)
* **Middle panel** → Live / paused image view
* **Right panel** → Gaussian fit plots of horizontal and vertical intensity profiles
