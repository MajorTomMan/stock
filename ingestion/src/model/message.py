class Message:
    def __init__(self, content: str, sender: str, timestamp: str):
        self.content = content
        self.sender = sender
        self.timestamp = timestamp

    def __repr__(self):
        return f"Message(content={self.content}, sender={self.sender}, timestamp={self.timestamp})"