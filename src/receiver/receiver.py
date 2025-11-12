import sys
import socket
import time
import select
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from fileWriter import FileWriter
from utils.config import IP_ADDRESS, DATA_SIZE, MSL, SEGMENT_SIZE, ReceiverState, SegmentDirection, SegmentStatus
from segment.segment import Segment, createACK
from logger.logger import Logger

receiverPort = int(sys.argv[1])
senderPort = int(sys.argv[2])
txtFileReceived = sys.argv[3]
maxWin = int(sys.argv[4])

class Receiver():
    def __init__(self, state, receiverPort, senderPort, txtFileReceived, maxWin):
        self.state = state
        self.receiverPort = receiverPort
        self.senderPort = senderPort
        self.txtFileReceived = txtFileReceived
        self.maxWin = maxWin

        self.receiverAddress = (IP_ADDRESS, receiverPort)
        self.senderAddress = (IP_ADDRESS, senderPort)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(self.receiverAddress)

        self.listening = True
        self.logger = Logger("receiver_log.txt")
        self.logger.clearLogFile()
        self.writer = FileWriter(txtFileReceived)
        self.timeSinceFirstSYN = None
    
    def listen(self):

        while self.listening:
        
            if self.state == ReceiverState.LISTEN:
            
                incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

                if incomingSegment:
                    
                    data, _ = self.sock.recvfrom(SEGMENT_SIZE)
                    segment = Segment.deserialise(data)
                        
                    if segment.isSYN():
                        print(f"Received SYN {segment.seqNo}")

                        self.timeSinceFirstSYN = time.time()
                        if segment.corrupted == True:
                            self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.CORRUPT)
                            continue
                        
                        self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                            time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.OK)
                        
                        ACKSegment = createACK(segment.seqNo + 1)
                        print(f"Sending ACK {ACKSegment.seqNo}")
                        self.sock.sendto(ACKSegment.serialise(), self.senderAddress)
                        self.logger.logEntry(ACKSegment.seqNo, ACKSegment.segmentTypeToString(), ACKSegment.payloadLength, 
                            time.time() - self.timeSinceFirstSYN, SegmentDirection.SENDER, SegmentStatus.OK)
                        
                        self.state = ReceiverState.ESTABLISHED

                    else:
                        print("Packet is not SYNACK")               

            elif self.state == ReceiverState.ESTABLISHED:

                print("In ESTABLISHED State")
                incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

                if incomingSegment:
                    
                    # Check for corrupted segment
                    data, _ = self.sock.recvfrom(SEGMENT_SIZE)

                    try:
                        segment = Segment.deserialise(data)
                    except UnicodeDecodeError:
                        self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.CORRUPT)
                        continue
                    print(f"Received Segment {segment.seqNo}")

                    if segment.corrupted == True: 
                        self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.CORRUPT)
                        continue
                        
                    if segment.isDATA():
                        self.writer.writeToFile(segment.data)
                        ACKSegment = createACK(segment.seqNo + segment.payloadLength)       
                    # FIN (initate closure)  
                    elif segment.isFIN():
                        self.state = ReceiverState.TIME_WAIT
                        ACKSegment = createACK(segment.seqNo + 1)
                    # Duplicate SYN (retransmission)
                    elif segment.isSYN():
                        ACKSegment = createACK(segment.seqNo + 1)
                    else:
                        raise ValueError("Unknown Segment Type")

                    self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                        time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.OK)
                    print(f"Sent ACK {ACKSegment.seqNo}")
                    self.sock.sendto(ACKSegment.serialise(), self.senderAddress)

                    self.logger.logEntry(ACKSegment.seqNo, ACKSegment.segmentTypeToString(), ACKSegment.payloadLength, 
                        time.time() - self.timeSinceFirstSYN, SegmentDirection.SENDER, SegmentStatus.OK)

            elif self.state == ReceiverState.TIME_WAIT:       
                
                print("In TIME_WAIT State")
                startTime = time.time()
                while time.time() - startTime < MSL:

                    incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

                    if incomingSegment:
        
                        data, _ = self.sock.recvfrom(SEGMENT_SIZE)
                        segment = Segment.deserialise(data)
                        
                        if segment.corrupted == True: 
                            self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.CORRUPT)
                            continue

                        if segment.isFIN():
                            self.logger.logEntry(segment.seqNo, segment.segmentTypeToString(), segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.RECEIVER, SegmentStatus.OK)

                            ACKSegment = createACK(segment.seqNo + 1)
                            print(f"Sent ACK {ACKSegment.seqNo}")
                            self.sock.sendto(ACKSegment.serialise(), self.senderAddress)
                            self.logger.logEntry(ACKSegment.seqNo, ACKSegment.segmentTypeToString(), ACKSegment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, SegmentDirection.SENDER, SegmentStatus.OK)
                
                self.state = ReceiverState.CLOSED

            elif self.state == ReceiverState.CLOSED:

                print("In CLOSED State")

                self.listening = False
                self.sock.close()

def callToLogger():
    pass

def main():

    receiver = Receiver(ReceiverState.LISTEN, receiverPort, senderPort, txtFileReceived, maxWin)
    receiver.listen()

if __name__ == "__main__":
    main()