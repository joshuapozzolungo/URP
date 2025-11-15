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

    # Check if window size is less than maxWin // DATA_SIZE
    def canAddtoWindow(self):

        return len(self.inFlightSegments.items()) < self.windowSize

    # Add segment to sliding window
    def addToWindow(self, segment:Segment):

        print(len(self.inFlightSegments.items()))
        print(self.windowSize)

        while True:
            # time.sleep(0.1)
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

                    return segment.seqNo
    
    # Use cumulative ACKs to acknowledge segments and remove from sliding window
    def ackSegment(self, segment:Segment):
        

        segmentsToBeACKed = []
        ackNo = segment.seqNo

        with self.lock:
            for seqNo, (_, inFlightsegment) in self.inFlightSegments.items():
                # Cumulative ACK, remove segments from sliding window
                endSeqNo = (seqNo + inFlightsegment.payloadLength) % MAX_SEQ

                if self.manageWrapAround(endSeqNo, ackNo):
                    segmentsToBeACKed.append(inFlightsegment)
            
            for seg in segmentsToBeACKed:
                self.inFlightSegments.pop(seg.seqNo)        

    # Wrap sequence numbers
    def manageWrapAround(self, a, b):
        return a == b or self.manageWrapAroundHelper(a, b)

    def manageWrapAroundHelper(self, a, b):
        return ((a < b and b - a < MAX_SEQ // 2) or 
                a > b and a - b > MAX_SEQ // 2)

    # Return oldest unacknowledged segment 
    def checkTimedOut(self):

        with self.lock:
            # Get oldest unacknowledged segment
            pair = self.getOldestUnACKedSegment()
            if pair is None:
                return False
            
            timeSent, oldestUnACKed = pair
            # Check if timeout
            if time.time() - timeSent >= self.rto:
                # Update the time (restarting the timer)
                self.inFlightSegments[oldestUnACKed.seqNo] = (time.time(), oldestUnACKed)
                return True
        
        return False       

    def getOldestUnACKedSegment(self):

        if not self.inFlightSegments:
            return None
        
        seqNo, (timeSent, segment) = min(self.inFlightSegments.items(), key=lambda x: x[1][0])
        return (timeSent, segment)
