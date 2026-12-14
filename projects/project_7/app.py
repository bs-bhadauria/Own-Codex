try:
    from flask import Flask
except ImportError:
    print("Flask module is not installed. Please install it using pip install flask.")
else:
    app = Flask(__name__)

    @app.route('/')
    def hello_world():
        return 'Hello, World!'

    if __name__ == '__main__':
        app.run(debug=True)