from flask import Flask, render_template, request, jsonify
import os

app = Flask(__name__, static_folder='static', template_folder='templates')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/share', methods=['POST'])
def share():
    # Web Share Target sends files with the name specified in manifest.json
    # In our case, it is 'images' as per SPEC.md
    files = request.files.getlist('images')
    info = []
    for f in files:
        # We'll use a dummy way to get size since content_length might not be reliable for multipart
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(0)
        info.append({
            "filename": f.filename,
            "content_type": f.content_type,
            "size": size
        })
    
    return jsonify({
        "message": "Received images via share target",
        "count": len(files),
        "files": info
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)