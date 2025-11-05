import serial
import threading
import re
import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import plotly.graph_objects as go
from collections import deque

# ============================
# CONFIG
# ============================
PORT = "COM6"      # your Arduino port
BAUD = 9600
REFRESH_MS = 100    # Dash refresh interval
MAX_POINTS = 300    # rolling window length

# ============================
# SERIAL READER
# ============================
ser = serial.Serial(PORT, BAUD, timeout=1)
data_lock = threading.Lock()
data_buffers = {}  # {var_name: deque of values}
pattern = re.compile(r"([\w_]+):(-?\d*\.?\d+)")

def read_serial():
    """Continuously read serial lines and update buffers."""
    global data_buffers
    while True:
        try:
            line = ser.readline().decode(errors='ignore').strip()
            if not line:
                continue
            matches = pattern.findall(line)
            if not matches:
                continue

            with data_lock:
                for name, val in matches:
                    try:
                        val = float(val)
                    except ValueError:
                        continue
                    if name not in data_buffers:
                        data_buffers[name] = deque(maxlen=MAX_POINTS)
                    data_buffers[name].append(val)
        except Exception as e:
            print("Serial error:", e)

threading.Thread(target=read_serial, daemon=True).start()

# ============================
# DASH APP
# ============================
app = dash.Dash(__name__)
app.layout = html.Div([
    html.H2("📈 Hapkit Live Data Plotter", style={'textAlign': 'center'}),
    dcc.Graph(id='live-plot', style={'height': '80vh'}),
    dcc.Interval(id='update-interval', interval=REFRESH_MS, n_intervals=0),
    html.Div(id='var-list', style={'textAlign': 'center', 'marginTop': 10})
])

# ============================
# CALLBACK
# ============================
@app.callback(
    [Output('live-plot', 'figure'),
     Output('var-list', 'children')],
    [Input('update-interval', 'n_intervals')]
)
def update_plot(_):
    with data_lock:
        # Copy data so we don’t block serial thread
        data_copy = {k: list(v) for k, v in data_buffers.items()}

    fig = go.Figure()
    if data_copy:
        for name, values in data_copy.items():
            fig.add_trace(go.Scatter(
                y=values,
                mode='lines',
                name=name
            ))

        fig.update_layout(
            template='plotly_dark',
            margin=dict(l=30, r=30, t=30, b=30),
            xaxis=dict(title='Samples', range=[0, MAX_POINTS]),
            yaxis=dict(title='Value'),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
    else:
        fig.update_layout(template='plotly_dark', margin=dict(l=30, r=30, t=30, b=30))
        fig.add_annotation(text="Waiting for serial data...",
                           showarrow=False, font=dict(size=20))

    var_text = f"Detected variables: {', '.join(data_copy.keys()) if data_copy else 'None'}"
    return fig, var_text

# ============================
# RUN
# ============================
if __name__ == "__main__":
    print("🚀 Open http://127.0.0.1:8050 in your browser.")
    app.run(debug=False)
