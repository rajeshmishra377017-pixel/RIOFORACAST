"""
Advanced Tkinter Weather App
Features:
 - Current weather + 5-day forecast (OpenWeatherMap)
 - Threaded API calls (GUI remains responsive)
 - Weather icons fetched and displayed
 - Celsius / Fahrenheit toggle
 - Basic caching to reduce repeated network calls
"""

import tkinter as tk
from tkinter import ttk, messagebox
import requests
from io import BytesIO
from PIL import Image, ImageTk
import threading
import time
from datetime import datetime

# -------------------------------
# ✅ Your OpenWeatherMap API key
# -------------------------------
API_KEY = "50ccaba025815adbe23703a6acfa259e"  # <--- your key is already here

# -------------------------------
# Constants and helper functions
# -------------------------------
OWM_BASE_WEATHER = "https://api.openweathermap.org/data/2.5/weather"
OWM_BASE_FORECAST = "https://api.openweathermap.org/data/2.5/forecast"
OWM_ICON_URL = "https://openweathermap.org/img/wn/{}@2x.png"

DEFAULT_CITY = "London"

# Simple in-memory cache: { (city, units): (timestamp, data) }
CACHE = {}
CACHE_TTL = 300  # seconds

def kelvin_to_celsius(k): return k - 273.15
def kelvin_to_fahrenheit(k): return (k - 273.15) * 9/5 + 32

def format_dt(ts):
    return datetime.fromtimestamp(ts).strftime("%a %d %b %H:%M")

# -------------------------------
# API call (separated for reuse)
# -------------------------------
def fetch_weather_data(city, units="metric"):
    key = (city.lower(), units)
    now = time.time()
    cached = CACHE.get(key)
    if cached and now - cached[0] < CACHE_TTL:
        return cached[1]["current"], cached[1]["forecast"]

    params_weather = {"q": city, "appid": API_KEY, "units": units}
    params_forecast = {"q": city, "appid": API_KEY, "units": units}

    r1 = requests.get(OWM_BASE_WEATHER, params=params_weather, timeout=10)
    r1.raise_for_status()
    cur = r1.json()

    r2 = requests.get(OWM_BASE_FORECAST, params=params_forecast, timeout=10)
    r2.raise_for_status()
    forecast = r2.json()

    CACHE[key] = (now, {"current": cur, "forecast": forecast})
    return cur, forecast

def get_icon_image(icon_code):
    if not icon_code:
        return None
    if icon_code in get_icon_image._cache:
        return get_icon_image._cache[icon_code]
    try:
        url = OWM_ICON_URL.format(icon_code)
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        im = Image.open(BytesIO(resp.content)).convert("RGBA")
        im = im.resize((80, 80), Image.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        get_icon_image._cache[icon_code] = photo
        return photo
    except Exception:
        return None

get_icon_image._cache = {}

# -------------------------------
# GUI Application
# -------------------------------
class WeatherApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Weather Pro")
        self.geometry("700x480")
        self.resizable(False, False)
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure("TButton", font=("Helvetica", 10, "bold"))
        style.configure("TLabel", font=("Helvetica", 10))
        self.units = "metric"
        self.unit_symbol = "°C"
        self.current_icon = None
        self._build_ui()
        self.city_entry.insert(0, DEFAULT_CITY)
        self.search_weather()

    def _build_ui(self):
        pad = 12
        container = ttk.Frame(self, padding=pad)
        container.pack(fill=tk.BOTH, expand=True)

        # Top section
        top_frame = ttk.Frame(container)
        top_frame.pack(fill=tk.X, pady=(0,10))
        ttk.Label(top_frame, text="City:", font=("Helvetica", 11)).pack(side=tk.LEFT, padx=(0,6))
        self.city_entry = ttk.Entry(top_frame, width=28, font=("Helvetica", 11))
        self.city_entry.pack(side=tk.LEFT)
        self.search_btn = ttk.Button(top_frame, text="Search", command=self.search_weather)
        self.search_btn.pack(side=tk.LEFT, padx=8)
        self.unit_btn = ttk.Button(top_frame, text="Switch to °F", command=self.toggle_units)
        self.unit_btn.pack(side=tk.LEFT)
        self.refresh_btn = ttk.Button(top_frame, text="Refresh", command=self.search_weather)
        self.refresh_btn.pack(side=tk.LEFT, padx=(8,0))

        # Middle section: Current weather
        card = ttk.Frame(container, relief=tk.RIDGE, padding=12)
        card.pack(fill=tk.X, pady=(0,12))
        left = ttk.Frame(card)
        left.pack(side=tk.LEFT, padx=(0,20))
        self.icon_label = ttk.Label(left)
        self.icon_label.pack()
        self.temp_label = ttk.Label(left, text="--", font=("Helvetica", 22, "bold"))
        self.temp_label.pack(pady=(6,0))
        right = ttk.Frame(card)
        right.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.city_label = ttk.Label(right, text="City, Country", font=("Helvetica", 16, "bold"))
        self.city_label.pack(anchor=tk.W)
        self.desc_label = ttk.Label(right, text="Weather description", font=("Helvetica", 11))
        self.desc_label.pack(anchor=tk.W, pady=(4,8))
        self.details_label = ttk.Label(right, text="Details: --", justify=tk.LEFT)
        self.details_label.pack(anchor=tk.W)

        # Lower section: Forecast
        forecast_frame = ttk.LabelFrame(container, text="5-day Forecast (3-hour intervals)")
        forecast_frame.pack(fill=tk.BOTH, expand=True)
        self.forecast_canvas = tk.Canvas(forecast_frame, height=160)
        self.forecast_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(forecast_frame, orient=tk.HORIZONTAL, command=self.forecast_canvas.xview)
        scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.forecast_canvas.configure(xscrollcommand=scrollbar.set)
        self.forecast_inner = ttk.Frame(self.forecast_canvas)
        self.forecast_canvas.create_window((0,0), window=self.forecast_inner, anchor='nw')
        self.forecast_inner.bind("<Configure>", lambda e: self.forecast_canvas.configure(scrollregion=self.forecast_canvas.bbox("all")))
        self.status = ttk.Label(self, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def set_status(self, text):
        self.status.config(text=text)
        self.update_idletasks()

    def toggle_units(self):
        if self.units == "metric":
            self.units = "imperial"
            self.unit_symbol = "°F"
            self.unit_btn.config(text="Switch to °C")
        else:
            self.units = "metric"
            self.unit_symbol = "°C"
            self.unit_btn.config(text="Switch to °F")
        self.search_weather()

    def search_weather(self):
        city = self.city_entry.get().strip()
        if not city:
            messagebox.showwarning("Input", "Please enter a city name.")
            return
        self.search_btn.config(state=tk.DISABLED)
        self.refresh_btn.config(state=tk.DISABLED)
        self.set_status(f"Loading weather for {city}...")
        thread = threading.Thread(target=self._thread_fetch, args=(city,), daemon=True)
        thread.start()

    def _thread_fetch(self, city):
        try:
            cur, forecast = fetch_weather_data(city, units=self.units)
            self.after(0, self._update_ui, cur, forecast)
        except requests.HTTPError as he:
            try:
                err = he.response.json().get("message", str(he))
            except Exception:
                err = str(he)
            self.after(0, lambda: messagebox.showerror("API Error", f"Could not fetch weather: {err}"))
            self.after(0, lambda: self.set_status("Error fetching data"))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", f"An error occurred: {e}"))
            self.after(0, lambda: self.set_status("Error"))
        finally:
            self.after(0, lambda: self.search_btn.config(state=tk.NORMAL))
            self.after(0, lambda: self.refresh_btn.config(state=tk.NORMAL))

    def _update_ui(self, cur, forecast):
        city_name = f"{cur.get('name', '')}, {cur.get('sys', {}).get('country', '')}"
        desc = cur.get('weather', [{}])[0].get('description', 'N/A').capitalize()
        icon_code = cur.get('weather', [{}])[0].get('icon')
        temp = cur.get('main', {}).get('temp')
        feels = cur.get('main', {}).get('feels_like')
        humidity = cur.get('main', {}).get('humidity')
        wind = cur.get('wind', {}).get('speed')
        dt = cur.get('dt')

        img = get_icon_image(icon_code)
        if img:
            self.icon_label.config(image=img)
            self.icon_label.image = img
        else:
            self.icon_label.config(image='')
            self.icon_label.image = None

        temp_str = f"{round(temp)}{self.unit_symbol}" if temp is not None else "--"
        self.temp_label.config(text=temp_str)
        self.city_label.config(text=city_name)
        self.desc_label.config(text=f"{desc} · Updated: {format_dt(dt) if dt else 'N/A'}")
        details = f"Feels like: {round(feels)}{self.unit_symbol if feels is not None else ''}\nHumidity: {humidity}%\nWind: {wind} {'m/s' if self.units=='metric' else 'mph'}"
        self.details_label.config(text=details)

        for child in self.forecast_inner.winfo_children():
            child.destroy()

        list_fore = forecast.get('list', [])
        padx = 8
        for idx, item in enumerate(list_fore):
            frame = ttk.Frame(self.forecast_inner, relief=tk.RIDGE, padding=8)
            frame.grid(row=0, column=idx, padx=(0 if idx==0 else padx, 0))
            ts = item.get('dt')
            tstr = datetime.fromtimestamp(ts).strftime("%a\n%H:%M")
            ttk.Label(frame, text=tstr, font=("Helvetica", 9, "bold")).pack()
            icon = item.get('weather', [{}])[0].get('icon')
            ic = get_icon_image(icon)
            if ic:
                lbl = ttk.Label(frame, image=ic)
                lbl.image = ic
                lbl.pack()
            t = item.get('main', {}).get('temp')
            ttk.Label(frame, text=f"{round(t)}{self.unit_symbol}", font=("Helvetica", 10, "bold")).pack()
            d = item.get('weather', [{}])[0].get('main', '')
            ttk.Label(frame, text=d, font=("Helvetica", 9)).pack()

        self.forecast_inner.update_idletasks()
        total_w = sum(child.winfo_width() + padx for child in self.forecast_inner.winfo_children())
        self.forecast_canvas.config(scrollregion=(0,0,total_w,160))
        self.set_status(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# -------------------------------
# ✅ Run directly
# -------------------------------
if __name__ == "__main__":
    app = WeatherApp()
    app.mainloop()
