from segment.segment import Segment

class ReceiverSummary():
    def __init__(self, fileName):
        self.originalData = 0
        self.totalData = 0
        self.originalSegments = 0
        self.totalSegments = 0
        self.corruptedSegments = 0
        self.duplicateSegments = 0
        self.totalAcks = 0
        self.duplicateAcks = 0

        self.fileName = fileName

    
    def logDuplicateSegment(self, segment:Segment):
        self.totalData += segment.payloadLength
        self.totalSegments += 1
        self.duplicateSegments += 1

    def logSegment(self, segment:Segment):
        self.originalData += segment.payloadLength
        self.originalSegments += 1
        self.totalData += segment.payloadLength
        self.totalSegments += 1
    
    def logDuplicateACK(self):
        self.duplicateAcks += 1
        self.totalAcks += 1

    def logACK(self):
        self.totalAcks += 1


    def logCorruptedSegment(self):
        self.corruptedSegments += 1
        self.totalSegments += 1
        self.totalAcks += 1

    
    def writeEntireSummary(self):
        originalData = "Original data received:"
        totalData = "Total data received:"
        originalSegments = "Original segments received:"
        totalSegments = "Total segments received:"
        corruptedSegments = "Corrupted segments discarded:"
        duplicateSegments = "Dupicate segments received:"
        totalAcks = "Total acks sent:"
        duplicateAcks = "Duplicate acks sent:"

        summary = f"\n\
{originalData:<40}{self.originalData}\n\
{totalData:<40}{self.totalData}\n\
{originalSegments:<40}{self.originalSegments}\n\
{totalSegments:<40}{self.totalSegments}\n\
{corruptedSegments:<40}{self.corruptedSegments}\n\
{duplicateSegments:<40}{self.duplicateSegments}\n\
{totalAcks:<40}{self.totalAcks}\n\
{duplicateAcks:<40}{self.duplicateAcks}\n"

        # Append summary to log file
        try:
            with open(self.fileName, "a") as f:
                f.write(summary)
        except Exception:
            pass