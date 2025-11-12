### Language and Structure of Code

For this assignment I opted to use Python and the structure of my code follows:

```
- src
    - logger
        + logger.py
    - PLC
        + PLC.py
    - receiver
        + receiver.py
        + fileWriter.py
        + receiver_log.txt
        + txtFileToReceive.txt
    - segment
        + segment.py
    - sender
        + sender.py
        + window.py
        + sender_log.txt
        + txtFileToSend.txt
    - utils
        + config.py
- report
    + report.md
```

### URP Protocol Implementation

#### Overall Program Design
The overall design of my program follows the control path stated by the assignment specification. I went for an object oriented approach, seperating each of the core logical components into their own classes. The program begins by the receiver entering the LISTENING state, waiting for a SYN Segment to be received. The sender then attempts to estbalish connection, retransmitting segments if they are lost or corrupted. Once the connection is successfully established, the sender begins reading bytes from the text file and creates DATA segments which are then added to the Sliding Window and transmitted. Background Threads are run to ACK any incoming segments and to retransmit if the timer expires. If an acknowledgement is received then the sliding window shifts.

#### Error Detection
My program uses a simple checksum for error detection. Upon creation of a segment, the program usees the construct module to create a pseudo Segment with the checksum set to zero. Upon creation of this pseudo segment, the checksum of the bytes is computed by breaking down the bytes into 16 bit chunks, adding them together and taking the one's complement of the final result. Upon receiving a segment, the checksum is then computed when the bytes are deserialised and if it is not zero, a bit error has occured.

#### Data Structure Design
To manage the states of the sender, I used an integer enum which contains the CLOSED, CLOSING, ESTABLISHED, FIN_WAIT and SYN_SENT states. Similarly I used an integer enum for the receiver which contains the LISTEN, ESTABLISHED, TIME_WAIT and CLOSED states. Furthermore, I used an enum for the different types of segments: DATA, FIN, ACK, SYN. The main data structure I used for my program was a dictionary to manage the in flight segments. This dictionary used the segment's sequence number as it's key and the value being a tuple containing the time it was sent and the segment object. Additionally, I used lists to obtain a list of the timed out packets to retransmit and for managing the bits of the segments (checksum and corrupting segments).

#### Operation of Sender
The sender first starts background threats that handle acknowledging segments and managing timeouts and then it attempts to establish a connection with the receiver. In `attemptEstablishConnection`, the sender creates a SYN segment using the randomly generated ISN and then sends it to the receiver via the PLC module, which can either drop, corrupt or send the packet normally. The state is updated to SYN_SENT and the timer then starts. The sender waits until timeout to receive an ACK otherwise it will retransmit. Once the ACK is received, the state is changed to ESTABLISHED and the sender begins reading byte chunks from the file to send. These chunks are encapsulated within a DATA segment and are added to the sliding window to be transmitted. Upon sending the last DATA segment, the sendeer transitions into the CLOSING state where it first waits for all in flight DATA segments to be acknowledged. Once this is completed, the sender sends a FIN segment to initiate a closure and enters the FIN_WAIT state. The sender waits until it receives an ACK for the FIN segment and finally enters the CLOSED state where it stops the threads, closes the socket and breaks from the loop.

#### Operation of Receiver
The receiver initiates an active listen, entering the LISTEN state. During this state, the receiver will wait to receive a SYN segment. This is managed by using the `select` specifically `select.select()` to see if any data has been sent to the socket to receive. If so, the receiver will use `recfrom()` from the `socket` module to capture the data. The segment object is then created using the class method `deserialise()` and if it is a SYN and not corrupted, the receiver will log the entry, send an ACK and transition to the ESTABLISHED state. Otherwise, the if the receiver receives a corrupted SYN or a non SYN segment it will simply log it and discard the segment, not sending any ACK. During the ESTABLISHED state the receiver can receive three different segments: DATA, FIN and SYN. If the receiver gets a duplicate SYN it is most likely that the initial ACK was lost or corrupted so it will simply transmit another ACK for the segment. If the segment is a DATA, the receiver will discard if it's corrupted or will write the data to the file and send and ACK. Finally, if the segment is a FIN, the receiver will transition into the TIME_WAIT state and send an ACK. The receiver stays in the TIME_WAIT state for a maximum of two MSL's in order to acknowledge any duplicate FIN's sent and then will finally enter the CLOSED state where it will stop listening and close the socket.