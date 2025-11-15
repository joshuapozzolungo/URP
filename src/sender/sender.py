import socket
import time
import os
import sys
import threading
import random
from collections import defaultdict

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from utils.config import SenderState, IP_ADDRESS, DATA_SIZE, EMPTY
from segment.segment import Segment, createDATA, createFIN, createSYN
from PLC.PLC import PLC
from window import SlidingWindow
from summary import SenderSummary

senderPort = int(sys.argv[1])
receiverPort = int(sys.argv[2])
txtFileToSend = sys.argv[3]
maxWin = int(sys.argv[4])
rto = int(sys.argv[5])
flp = float(sys.argv[6])
rlp = float(sys.argv[7])
fcp = float(sys.argv[8])
rcp = float(sys.argv[9])

class Sender():
    def __init__(self, state, senderPort, receiverPort, txtFileToSend):
        self.state = state
        self.senderPort = senderPort
        self.dest = receiverPort
        self.txtFileToSend = txtFileToSend
        self.rto = rto / 1000
        
        self.ISN = random.randint(0, 2**16 - 1)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.senderAddress = (IP_ADDRESS, senderPort)
        self.receiverAddress = (IP_ADDRESS, receiverPort)

        self.sock.bind(self.senderAddress)

        self.dupACKs = defaultdict(int)
        self.summary = SenderSummary("sender_log.txt")

        self.PLC = PLC(self.sock, self.receiverAddress, time.time(), flp, 
                       fcp, rlp, rcp, rto / 1000, self.summary)
        self.slidingWindow = SlidingWindow(maxWin, self.ISN, rto / 1000)

        self.isConnectionEstablished = False
        self.sending = True
        self.timeoutThread = None
        self.ackThread = None



    def startThreads(self):

        self.timeoutThread = threading.Thread(target=self.handleTimeOuts)
        self.ackThread = threading.Thread(target=self.handleACKs)

        self.timeoutThread.start()
        self.ackThread.start()
    
    def stopThreads(self):
        self.timeoutThread.join(timeout=1.0)
        self.ackThread.join(timeout=1.0)

    def attemptEstablishConnection(self):

        SYNSegment = createSYN(self.ISN)
        print(f"sending SYN {SYNSegment.seqNo}")

        self.PLC.sendTo(SYNSegment)
        self.summary.logSentSegment(SYNSegment)

        self.state = SenderState.SYN_SENT

        timeSent = time.time()
        while self.isConnectionEstablished == False:
            
            # Retransmission
            if time.time() - timeSent >= self.rto:
                  print(f"retransmitting SYN {SYNSegment.seqNo}")
                  
                  self.PLC.sendTo(SYNSegment)
                  self.summary.logTimeoutRetransmission(SYNSegment)

                  timeSent = time.time()


    def attemptCloseConnection(self):
        # All DATA Packets have been ACKed
        if self.allDataAcknowledged() == True:

            FINSegment = createFIN(self.slidingWindow.currentSeqNo)

            self.PLC.sendTo(FINSegment)
            self.summary.logSentSegment(FINSegment)
            self.state = SenderState.FIN_WAIT

            timeSent = time.time()

            while self.state == SenderState.FIN_WAIT:

                # Retransmission
                if time.time() - timeSent >= self.rto:
                    
                    self.PLC.sendTo(FINSegment)
                    self.summary.logTimeoutRetransmission(FINSegment)

                    timeSent = time.time()

    def allDataAcknowledged(self):
        return len(self.slidingWindow.inFlightSegments) == EMPTY

    def send(self):
        
        self.startThreads()
        self.attemptEstablishConnection()

        while self.sending:

            if self.state == SenderState.ESTABLISHED:

                if not os.path.exists(self.txtFileToSend):
                    print("File does not exists")
                    return False
            
                with open(self.txtFileToSend, "rb") as f:

                    while True:
                        try:
                            data = f.read(DATA_SIZE)
                            
                            # End of file reached
                            if not data:
                                self.state = SenderState.CLOSING
                                break
                            
                            # Assign Sequence Number within sliding window
                            DATASegment = createDATA(0 ,data)
                            seqNo = self.slidingWindow.addToWindow(DATASegment)

                            self.PLC.sendTo(DATASegment)
                            self.summary.logSentSegment(DATASegment)

                        except Exception:
                            pass
            
            elif self.state == SenderState.CLOSING:
                
                # Send FIN Segment to initiate Closure
                self.attemptCloseConnection()
                pass

            elif self.state == SenderState.FIN_WAIT:
                # Waiting for Thread to acknowledge FIN_ACK
                pass

            elif self.state == SenderState.CLOSED:

                self.sending = False
                self.stopThreads()
                self.sock.close()

    
    def handleACKs(self):
        
        while self.sending:

            try:
                ACKSegment:Segment = self.PLC.recvFrom()
                print(self.slidingWindow.inFlightSegments)
                print("back from PLC")
                if (ACKSegment.isACK() and 
                    ACKSegment.corrupted == False):
                    print(f"received ACK {ACKSegment.seqNo} ")
                    # SYN ACK received
                    if (self.state == SenderState.SYN_SENT and 
                        self.isConnectionEstablished == False):
                        print("got SYN_ACK specifically")
                        self.slidingWindow.currentSeqNo = ACKSegment.seqNo
                        self.state = SenderState.ESTABLISHED
                        self.isConnectionEstablished = True
                    # DATA ACK received during ESTBALISHMENT or CLOSING 
                    elif (self.state == SenderState.ESTABLISHED or 
                          self.state == SenderState.CLOSING):
                        print("got DATA_ACK specifically")
                        self.slidingWindow.ackSegment(ACKSegment)
                        self.fastRestransmit(ACKSegment)
                        print(f"unacked segments {self.slidingWindow.inFlightSegments}")
                    # FIN ACK received
                    elif self.state == SenderState.FIN_WAIT:
                        print("got FIN_ACK specifically")
                        self.slidingWindow.currentSeqNo = ACKSegment.seqNo
                        self.state = SenderState.CLOSED
                else:
                    if ACKSegment.corrupted == True:
                       self.summary.logCorruptedACK()
                    print("Non ACK packet received or corrupted")
            except Exception as e:
                print(e)
                pass

    def fastRestransmit(self, ACKSegment:Segment):

        self.dupACKs[ACKSegment.seqNo] += 1

        if self.dupACKs[ACKSegment.seqNo] > 1:
            self.summary.logDuplicateACK()

        if self.dupACKs[ACKSegment.seqNo] >= 4:

            # Reset dupACK count
            self.dupACKs[ACKSegment.seqNo] = 0

            _, segment = self.slidingWindow.getOldestUnACKedSegment()
            self.slidingWindow.inFlightSegments[segment.seqNo] = (time.time(), segment)

            self.PLC.sendTo(segment)
            self.summary.logFastRetransmission(segment)


    def handleTimeOuts(self):
        
        while self.sending:
            try:    
                if self.slidingWindow.checkTimedOut() == True:

                    _, timedOutSegment = self.slidingWindow.getOldestUnACKedSegment()
                    
                    # Reset timer and retransmit
                    self.PLC.sendTo(timedOutSegment)
                    self.summary.logTimeoutRetransmission(timedOutSegment)
                
                # To allow Sliding Window Time to Update 
                time.sleep(0.1)

            except Exception:
                pass


def main():

    random.seed()
    sender = Sender(SenderState.CLOSED, senderPort, receiverPort, txtFileToSend)
    sender.send()
    print("hello")
    sender.summary.writeEntireSummary("sender_log.txt")

if __name__ == "__main__":
    main()