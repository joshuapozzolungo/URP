import os

class FileWriter():
    def __init__(self, fileName):
        self.fileName = fileName

        # Check if file exists already, if it does clear it
        if os.path.exists(fileName):
            open(fileName, "w").close()

    
    def writeToFile(self, data):        
        try:
            with open(self.fileName, "a") as f:
                f.write(data)
        except Exception:
            pass