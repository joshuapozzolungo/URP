import time
import random
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from logger.logger import Logger
from segment.segment import Segment
from utils.config import SEGMENT_SIZE, SegmentStatus, SegmentDirection

class PLC():
    def __init__(self, senderSocket, receiverAddress, timeSinceFirstSYN, flp, fcp, rlp, rcp):
        self.senderSocket = senderSocket
        self.timeSinceFirstSYN = timeSinceFirstSYN
        self.receiverAddress = receiverAddress
        self.flp = flp
        self.fcp = fcp
        self.rlp = rlp
        self.rcp = rcp

        self.logger = Logger("sender_log.txt")
        self.logger.clearLogFile()
    
    def sendTo(self, segment:Segment):

        random.seed()
        r = random.random()

        # DROP case
        if r < self.flp:
            status = SegmentStatus.DROP
        # CORRUPT case
        elif r < self.fcp:
            status = SegmentStatus.CORRUPT
            segmentToBeSent = self.flipBit(segment.serialise())
        # OK case
        else:
            status = SegmentStatus.OK
            segmentToBeSent = segment.serialise()

        self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                time.time() - self.timeSinceFirstSYN, SegmentDirection.SENDER, status)
        
        if status != SegmentStatus.DROP:
            print("send packet")
            self.senderSocket.sendto(segmentToBeSent, self.receiverAddress)

    def recvFrom(self):

        random.seed()
        r = random.random()

        data, _ = self.senderSocket.recvfrom(SEGMENT_SIZE)
        # DROP case
        if r < self.rlp:
            status = SegmentStatus.DROP
        # CORRUPT case
        elif r < self.rcp:
            # Flip one bit
            status = SegmentStatus.CORRUPT
            data = self.flipBit(data)
            segment:Segment = Segment.deserialise(data)
        # OK case
        else:
            status = SegmentStatus.OK
            segment:Segment = Segment.deserialise(data)

        self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                        time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, status)

        if status != SegmentStatus.DROP:
            return segment

    def flipBit(self, data):

        bits = ''.join(format(b, '08b') for b in data)
        bits = list(bits)
        randomBit = random.randint(32, len(bits) - 1)

        if bits[randomBit] == "0":
            bits[randomBit] = "1"
        else:
            bits[randomBit] = "0"

        data = bytes(int(''.join(bits[i:i+8]), 2) for i in range(0, len(bits), 8))

        return data