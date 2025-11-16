import sys
import socket
import time
import select
import os
from collections import defaultdict

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from fileWriter import FileWriter
from utils.config import ReceiverState, SegmentDirection, SegmentStatus, \
                         IP_ADDRESS, MSL, SEGMENT_SIZE
from segment.segment import Segment, createACK
from logger.logger import Logger
from receiverwindow import ReceiverWindow
from summary import ReceiverSummary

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
        self.lastACK = None

        self.receiverWindow = ReceiverWindow(maxWin, txtFileReceived)
        # Keep track of duplicate segments and ACKs (contains sequence nums)
        self.segmentsRecieved = set()
        self.ACKsSent = set()
        self.summary = ReceiverSummary("receiver_log.txt")
    
    def establishConnection(self):

        incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

        if incomingSegment:
            
            data, _ = self.sock.recvfrom(SEGMENT_SIZE)
            segment = Segment.deserialise(data)
                
            if segment.isSYN():

                self.timeSinceFirstSYN = time.time()

                if segment.corrupted == True:
                    self.callToLogger(segment.seqNo, 
                                        segment.segmentTypeToString(), 
                                        segment.payloadLength, 
                                        time.time() - self.timeSinceFirstSYN, 
                                        SegmentDirection.RECEIVER, 
                                        SegmentStatus.CORRUPT)
                    self.summary.logCorruptedSegment()
                    return
                
                self.callToLogger(segment.seqNo, 
                                    segment.segmentTypeToString(), 
                                    segment.payloadLength, 
                                    time.time() - self.timeSinceFirstSYN, 
                                    SegmentDirection.RECEIVER, 
                                    SegmentStatus.OK)
                
                ACKSegment = createACK(segment.seqNo + 1)
                self.recordSummary(segment, ACKSegment)
                self.receiverWindow.nextExpectedByte = ACKSegment.seqNo

                self.sock.sendto(ACKSegment.serialise(), self.senderAddress)
                self.callToLogger(ACKSegment.seqNo, 
                                    ACKSegment.segmentTypeToString(), 
                                    ACKSegment.payloadLength, 
                                    time.time() - self.timeSinceFirstSYN, 
                                    SegmentDirection.SENDER, 
                                    SegmentStatus.OK)
                
                self.state = ReceiverState.ESTABLISHED

        else:
            print("Packet is not SYNACK")               


    def tearDownConnection(self):
        startTime = time.time()

        while time.time() - startTime < MSL:

            incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

            if incomingSegment:

                data, _ = self.sock.recvfrom(SEGMENT_SIZE)
                segment = Segment.deserialise(data)
                
                # Segment is corrputed, log it and discard
                if segment.corrupted == True: 
                    self.callToLogger(segment.seqNo, 
                                        segment.segmentTypeToString(), 
                                        segment.payloadLength, 
                                        time.time() - self.timeSinceFirstSYN, 
                                        SegmentDirection.RECEIVER, 
                                        SegmentStatus.CORRUPT)
                    self.summary.logCorruptedSegment()
                    continue

                if segment.isFIN():
                    
                    # Log the received FIN
                    self.callToLogger(segment.seqNo, 
                                        segment.segmentTypeToString(), 
                                        segment.payloadLength, 
                                        time.time() - self.timeSinceFirstSYN, 
                                        SegmentDirection.RECEIVER, 
                                        SegmentStatus.OK)

                    # Create and send ACK, log the sent segment
                    ACKSegment = createACK(segment.seqNo + 1)
                    self.recordSummary(segment, ACKSegment)
                    self.sock.sendto(ACKSegment.serialise(), 
                                        self.senderAddress)
                    self.callToLogger(ACKSegment.seqNo, 
                                        ACKSegment.segmentTypeToString(), 
                                        ACKSegment.payloadLength, 
                                        time.time() - self.timeSinceFirstSYN, 
                                        SegmentDirection.SENDER, 
                                        SegmentStatus.OK)
        
        self.state = ReceiverState.CLOSED

    def receiveData(self):

        incomingSegment, _, _ = select.select([self.sock], [], [], 0.1)

        if incomingSegment:
            
            # Check for corrupted segment
            data, _ = self.sock.recvfrom(SEGMENT_SIZE)

            # UnicodeDecodeError can occur due to flipping bit and resulting
            # in incorrect byte format
            try:
                segment = Segment.deserialise(data)
            except UnicodeDecodeError:
                self.callToLogger(segment.seqNo, 
                                    segment.segmentTypeToString(), 
                                    segment.payloadLength, 
                                    time.time() - self.timeSinceFirstSYN, 
                                    SegmentDirection.RECEIVER, 
                                    SegmentStatus.CORRUPT)
                self.summary.logCorruptedSegment()
                return            

            if segment.corrupted == True: 
                self.callToLogger(segment.seqNo, 
                                    segment.segmentTypeToString(), 
                                    segment.payloadLength, 
                                    time.time() - self.timeSinceFirstSYN, 
                                    SegmentDirection.RECEIVER, 
                                    SegmentStatus.CORRUPT)
                self.summary.logCorruptedSegment()
                return            
            
            if segment.isSYN():
                ACKSegment = createACK(segment.seqNo + 1)
            elif segment.isFIN():
                self.state = ReceiverState.TIME_WAIT
                ACKSegment = createACK(segment.seqNo + 1)
            elif segment.isDATA():
                if self.receiverWindow.canAddToWindow(segment):
                    self.receiverWindow.addToWindow(segment)
                ACKSegment = self.receiverWindow.bufferSegment(segment)
            else:
                raise ValueError("Unknown Segment Type")
            
            self.recordSummary(segment, ACKSegment)
            self.callToLogger(segment.seqNo, 
                                segment.segmentTypeToString(), 
                                segment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, 
                                SegmentDirection.RECEIVER, 
                                SegmentStatus.OK)

            # Sending ACK
            self.sock.sendto(ACKSegment.serialise(), self.senderAddress)
            self.callToLogger(ACKSegment.seqNo, 
                                ACKSegment.segmentTypeToString(), 
                                ACKSegment.payloadLength, 
                                time.time() - self.timeSinceFirstSYN, 
                                SegmentDirection.SENDER, 
                                SegmentStatus.OK)

    def listen(self):

        while self.listening:
        
            if self.state == ReceiverState.LISTEN:

                self.establishConnection()

            elif self.state == ReceiverState.ESTABLISHED:

               self.receiveData()

            elif self.state == ReceiverState.TIME_WAIT:       
                
                self.tearDownConnection()

            elif self.state == ReceiverState.CLOSED:

                self.listening = False
                self.sock.close()


    def callToLogger(self, seqNo, segmentType, payloadLength, 
                     timeSent, direction, status):

        self.logger.logEntry(seqNo, segmentType, payloadLength, 
                             timeSent, direction, status)


    def recordSummary(self, segmentReceived:Segment, ACKSegment:Segment):
        # For summary statistics
        if segmentReceived.seqNo in self.segmentsRecieved:
            self.summary.logDuplicateSegment(segmentReceived)
        else:
            self.summary.logSegment(segmentReceived)
            self.segmentsRecieved.add(segmentReceived.seqNo)


        if not segmentReceived.isFIN() and not segmentReceived.isSYN():
            isDuplicateACK = (
                ACKSegment.seqNo == self.lastACK and
                segmentReceived.seqNo != self.receiverWindow.nextExpectedByte
            )
        else:
            isDuplicateACK = False

        if isDuplicateACK:
            self.summary.logDuplicateACK()
        else:
            self.summary.logACK()
        
        self.lastACK = ACKSegment.seqNo
        


def main():

    receiver = Receiver(ReceiverState.LISTEN, receiverPort, 
                        senderPort, txtFileReceived, maxWin)
    receiver.listen()
    receiver.summary.writeEntireSummary()

if __name__ == "__main__":
    main()