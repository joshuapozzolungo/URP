import os

class Logger():
    def __init__(self, fileName):
        self.fileName = fileName

    def logEntry(self, seqNo, segmentType, payloadLength, time, direction, status):

        time = round(time * 1000, 2)
        time = "{:.2f}".format(time)

        entry = f"{direction:<10}{status:<10}{time:<10}{segmentType:<10}{seqNo:<10}{payloadLength:<10}\n"
        
        # Append log entries to file
        try:
            with open(self.fileName, "a") as f:
                f.write(entry)
        except Exception:
            pass
    
    def clearLogFile(self):
        
        if os.path.exists(self.fileName):
            open(self.fileName, "w").close()



