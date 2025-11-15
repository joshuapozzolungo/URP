from segment.segment import Segment
from utils.config import SegmentStatus, SegmentDirection

class SenderSummary():
    def __init__(self, fileName):
        self.originalData = 0
        self.totalData = 0
        self.originalSegments = 0
        self.totalSegments = 0
        self.timeoutRetransmissions = 0
        self.fastRetransmissions = 0
        self.duplicateAckReceived = 0
        self.corruptedAckReceived = 0
        self.PLCForwardDropped = 0
        self.PLCForwardCorrupt = 0
        self.PLCReverseDropped = 0
        self.PLCReverseCorrupt = 0

        self.fileName = fileName
    
    def logSentSegment(self, segment:Segment):
        self.originalData += segment.payloadLength
        self.totalData += segment.payloadLength
        self.originalSegments += 1
        self.totalSegments += 1
    
    def logTimeoutRetransmission(self, segment:Segment):
        self.totalData += segment.payloadLength
        self.totalSegments += 1
        self.timeoutRetransmissions += 1


    def logFastRetransmission(self, segment:Segment):
        self.fastRetransmissions += 1
        self.totalData += segment.payloadLength
        self.totalSegments += 1


    def logDuplicateACK(self):
        self.duplicateAckReceived += 1

    def logCorruptedACK(self):
        self.corruptedAckReceived += 1

    def logPLCStats(self, status, direction):

        if status == SegmentStatus.CORRUPT and direction == SegmentDirection.SENDER:
            self.PLCForwardCorrupt += 1
        elif status == SegmentStatus.CORRUPT and direction == SegmentDirection.RECEIVER:
            self.PLCReverseCorrupt += 1
        elif status == SegmentStatus.DROP and direction == SegmentDirection.SENDER:
            self.PLCForwardDropped += 1
        elif status == SegmentStatus.DROP and direction == SegmentDirection.RECEIVER:
            self.PLCReverseDropped += 1
    
    def writeEntireSummary(self, fileName):
        originalData = "Original data sent:"
        totalData = "Total data sent:"
        originalSegments = "Original segments sent:"
        totalSegments = "Total segments sent:"
        timeoutTransmissions = "Timeout retransmissions:"
        fastTransmissions = "Fast retransmissions:"
        dupAcks = "Duplicate acks received:"
        corruptAcks = "Corrupted acks discarded:"
        PLCForwardDrop = "PLC forward segments dropped:"
        PLCForwardCorrupt = "PLC forward segments corrupted:"
        PLCReverseDrop = "PLC reverse segments dropped:"
        PLCReverseCorrupt = "PLC reverse segments corrupted:"


        summary = f"\n\
{originalData:<40}{self.originalData}\n\
{totalData:<40}{self.totalData}\n\
{originalSegments:<40}{self.originalSegments}\n\
{totalSegments:<40}{self.totalSegments}\n\
{timeoutTransmissions:<40}{self.timeoutRetransmissions}\n\
{fastTransmissions:<40}{self.fastRetransmissions}\n\
{dupAcks:<40}{self.duplicateAckReceived}\n\
{corruptAcks:<40}{self.corruptedAckReceived}\n\
{PLCForwardDrop:<40}{self.PLCForwardDropped}\n\
{PLCForwardCorrupt:<40}{self.PLCForwardCorrupt}\n\
{PLCReverseDrop:<40}{self.PLCReverseDropped}\n\
{PLCReverseCorrupt:<40}{self.PLCReverseCorrupt}"

        # Append summary to log file
        try:
            with open(self.fileName, "a") as f:
                f.write(summary)
        except Exception:
            pass