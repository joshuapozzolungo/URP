from enum import IntEnum, StrEnum
"""
Configuration file containing constants for our URP Protocol
"""
EMPTY = 0

# Constants with Segments
SEGMENT_SIZE = 1006
HEADER_SIZE = 6
DATA_SIZE = SEGMENT_SIZE - HEADER_SIZE
MSL = 2
MAX_SEQ = 2**16

ACK_BIT = 29
SYN_BIT = 30
FIN_BIT = 31

ACK_FLAG = 0
SYN_FLAG = 1
FIN_FLAG = 2

# Constants with network
IP_ADDRESS = "127.0.0.1"

# Enums for Logging
class SegmentStatus(StrEnum):
    DROP = "drp"
    CORRUPT = "crp"
    OK = "ok"

class SegmentDirection(StrEnum):
    SENDER = "snd"
    RECEIVER = "rcv"

# Enums for State and Segment Types
class SenderState(IntEnum):
    SYN_SENT = 1
    ESTABLISHED = 2
    CLOSING = 3
    FIN_WAIT = 4
    CLOSED = 5
    FINAL_CLOSE = 6

class ReceiverState(IntEnum):
    LISTEN = 1
    ESTABLISHED = 2
    TIME_WAIT = 3
    CLOSED = 4

class SegmentType(IntEnum):
    SYN = 1
    DATA = 2
    ACK = 3
    FIN = 4