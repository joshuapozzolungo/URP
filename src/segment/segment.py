import random
import os
import sys
from construct import BitsInteger, Bytes, Struct, BitStruct

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from utils.config import SegmentType, HEADER_SIZE, ACK_BIT, \
                         SYN_BIT, FIN_BIT, ACK_FLAG, SYN_FLAG, FIN_FLAG

class Segment():
    def __init__(self, segmentType, seqNo, data, flags):
        self.segmentType = segmentType

        if seqNo >= (2**16 - 1):
            self.seqNo = seqNo % 2**16
        else:
            self.seqNo = seqNo

        self.data = data
        self.payloadLength = len(data)
        self.flags = flags
        self.corrupted = False
    
    def serialise(self):
        # Overall structure of byte object
        header = BitStruct(
            "Sequence Number" / BitsInteger(16),
            "reserved" / BitsInteger(13),
            "ACK" / BitsInteger(1),
            "SYN" / BitsInteger(1),
            "FIN" / BitsInteger(1),
            "Error Detection" / BitsInteger(16)
        )

        segment = Struct(
            "URP Header" / header,
            "URP Payload" / Bytes(len(self.data))
        )

        # Create pseudo segment where error detection isn't set yet
        pseudoSegment = segment.build({
            "URP Header": {
                "Sequence Number": self.seqNo,
                "reserved": 0,
                "ACK": self.flags[ACK_FLAG],
                "SYN": self.flags[SYN_FLAG],
                "FIN": self.flags[FIN_FLAG],
                "Error Detection": 0
            },
            "URP Payload": self.data
        })

        checksum = self.computeCheckSum(pseudoSegment)

        # URP Payload could either be zero or non zero depending on segment type
        fullSegment = segment.build({
            "URP Header": {
                "Sequence Number": self.seqNo,
                "reserved": 0,
                "ACK": self.flags[ACK_FLAG],
                "SYN": self.flags[SYN_FLAG],
                "FIN": self.flags[FIN_FLAG],
                "Error Detection": checksum
            },
            "URP Payload": self.data
        })

        return fullSegment

    @classmethod
    def deserialise(cls, data):
        
        # Convert bytes into bits 
        bits = ''.join(format(b, '08b') for b in data)

        # Get Segment type
        seqNo = int(bits[:16], 2)
        if int(bits[ACK_BIT]) == 1:
            segment:Segment = createACK(seqNo)
        elif int(bits[SYN_BIT]) == 1:
            segment:Segment = createSYN(seqNo)
        elif int(bits[FIN_BIT]) == 1:
            segment:Segment = createFIN(seqNo)
        else:
            payload = data[HEADER_SIZE:].decode(errors="replace")
            segment:Segment = createDATA(seqNo, payload)
        
        checksum = segment.computeCheckSum(data)

        # Segment is corrupted if not equal to 0
        if checksum != 0:
            segment.corrupted = True

        return segment
        
    def computeCheckSum(self, data):


        total = 0
        for i in range(0, len(data), 2):
            # concatenates bytes into 16 bit chunks
            if i + 1 < len(data):
                word = (data[i] << 8) + data[i + 1]
            else:
                word = data[i] << 8
            
            # Binary addition
            total += word
            # Accounts for wrap around
            total = (total & 0xFFFF) + (total >> 16)
        
        # Take the one's complement
        return ~total & 0xFFFF
    
    def segmentTypeToString(self):
        if self.isSYN():
            return "SYN"
        elif self.isACK():
            return "ACK"
        elif self.isDATA():
            return "DATA"
        elif self.isFIN():
            return "FIN"
        else:
            raise ValueError("Unknown Segment Type")

    def isSYN(self):
        return self.segmentType == SegmentType.SYN
    
    def isFIN(self):
        return self.segmentType == SegmentType.FIN
    
    def isDATA(self):
        return self.segmentType == SegmentType.DATA
    
    def isACK(self):
        return self.segmentType == SegmentType.ACK


def createSYN(ISN):
    return Segment(SegmentType.SYN, ISN, b"", [0, 1, 0])

def createDATA(seqNo, data):
    return Segment(SegmentType.DATA, seqNo, data, [0, 0, 0])

def createACK(seqNo):
    return Segment(SegmentType.ACK, seqNo, b"", [1, 0, 0])

def createFIN(seqNo):  
    return Segment(SegmentType.FIN, seqNo, b"", [0, 0, 1])