import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from utils.config import DATA_SIZE, MAX_SEQ
from segment.segment import Segment, createACK
from fileWriter import FileWriter

class ReceiverWindow():

    def __init__(self, maxWin, txtFileReceived):
        self.windowSize = maxWin // DATA_SIZE
        self.nextExpectedByte = None

        # seqNo : segment
        self.buffer = {}
        self.writer = FileWriter(txtFileReceived)
    
    def canAddToWindow(self, segment:Segment):

        return len(self.buffer.items()) < self.windowSize and segment.seqNo >= self.nextExpectedByte

    def addToWindow(self, segment:Segment):
        
        print(f"adding {segment.seqNo} to window")
        self.buffer[segment.seqNo] = segment

    def bufferSegment(self, segment:Segment):

        # Got next expected segment
        if segment.seqNo == self.nextExpectedByte:
            print(f"delivering {segment.seqNo} data")
            self.deliverData(segment)
            self.nextExpectedByte = (self.nextExpectedByte + segment.payloadLength) % MAX_SEQ

            # Slide the window
            while self.nextExpectedByte in self.buffer:
                
                segmentInBuffer = self.buffer[self.nextExpectedByte]
                print(f"delivering {segmentInBuffer.seqNo} data")
                self.deliverData(segmentInBuffer)
                self.nextExpectedByte = (self.nextExpectedByte + segmentInBuffer.payloadLength) % MAX_SEQ

        # Received large seqNo (Add to buffer)
        elif self.seq_after(segment.seqNo, self.nextExpectedByte):

            self.buffer[segment.seqNo] = segment

        # Duplicate segment that's already been delivered
        elif self.seq_before(segment.seqNo, self.nextExpectedByte):
            pass

        ACKSegment = createACK(self.nextExpectedByte)
        print(f"next expected byte {ACKSegment.seqNo}")
        return ACKSegment

    # True if a is before b in modulo space
    def seq_before(self, a, b):
        return ((a - b) & 0xFFFF) > 0x8000

    # True if a is after b in modulo space
    def seq_after(self, a, b):
        return ((b - a) & 0xFFFF) > 0x8000

    def deliverData(self, segment):

        self.writer.writeToFile(segment.data)
        self.buffer.pop(segment.seqNo, None)