"""Flask web app serving the iRacing telemetry analysis dashboard."""
import argparse
import pathlib
import sys

from flask import Flask, jsonify, render_template

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from iracing_analyzer.report_source import load_report, resolve_report  # noqa: E402

app = Flask(__name__)
_data_path = None  # None = report.json if present, else the bundled sample


@app.route("/")
def index():
    return render_template("index.html", data=load_report(_data_path))


@app.route("/api/data")
def api_data():
    return jsonify(load_report(_data_path))


def main():
    parser = argparse.ArgumentParser(description="iRacing telemetry dashboard")
    parser.add_argument("--data", help="Path to report.json (default: report.json, else sample data)")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--host", default="127.0.0.1",
                        help="Use 0.0.0.0 to let other devices on your network open it")
    args = parser.parse_args()
    global _data_path
    _data_path = args.data
    print(f"Data: {resolve_report(_data_path)}")
    print(f"Dashboard: http://localhost:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
