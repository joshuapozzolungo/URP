import threading
import time
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from utils.config import DATA_SIZE, MAX_SEQ
from segment.segment import Segment

class SlidingWindow():
    def __init__(self, maxWin, ISN, rto):
        self.windowSize = maxWin // DATA_SIZE
        self.base = ISN
        self.currentSeqNo = ISN
        self.rto = rto

        self.inFlightSegments = {}

        self.lock = threading.Lock()

    def canAddtoWindow(self):

        return len(self.inFlightSegments.items()) < self.windowSize


    def addToWindow(self, segment:Segment):

        while True:
            with self.lock:
                # Essentially the segment will wait here until window slides
                if self.canAddtoWindow():
                    
                    segment.seqNo = self.currentSeqNo
                    self.currentSeqNo += segment.payloadLength

                    if segment.seqNo >= 2**16 - 1:
                        segment.seqNo = segment.seqNo % 2**16
                    
                    if self.currentSeqNo >= 2**16 - 1:
                        self.currentSeqNo = self.currentSeqNo % 2**16

                    self.inFlightSegments[segment.seqNo] = (time.time(), segment)
                    print(f"added {segment.seqNo} to sliding window")

                    return segment.seqNo
    
    def ackSegment(self, segment:Segment):
        
        segmentsToBeACKed = []
        ackNo = segment.seqNo
        with self.lock:
            for seqNo, (_, inFlightsegment) in self.inFlightSegments.items():
                # Cumulative ACK, remove segments from sliding window
                endSeqNo = seqNo + inFlightsegment.payloadLength % MAX_SEQ

                if self.manageWrapAround(endSeqNo, ackNo):
                    print(f"ACKing {inFlightsegment.seqNo}")
                    segmentsToBeACKed.append(inFlightsegment)
            
            for seg in segmentsToBeACKed:
                self.inFlightSegments.pop(seg.seqNo)

    def manageWrapAround(self, a, b):
        return a == b or self.manageWrapAroundHelper(a, b)

    def manageWrapAroundHelper(self, a, b):
        return ((a < b and b - a < MAX_SEQ // 2) or 
                a > b and a - b > MAX_SEQ // 2)

    def getTimedOutPackets(self):
        
        timedOutSegments = []

        with self.lock:
            for seqNo, (timeSent, segment) in self.inFlightSegments.items():
                if time.time() - timeSent >= self.rto:
                    # Update the time
                    self.inFlightSegments[seqNo] = (time.time(), segment)
                    timedOutSegments.append(segment)
        
        return timedOutSegments        
