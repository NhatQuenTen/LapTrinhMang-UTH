BEGIN CLIENT
    CREATE socket client (IPv4, TCP)
    KẾT NỐI đến server (host, port)
    
    TẠO một thread để liên tục nhận message từ server
    
    WHILE True DO
        INPUT message từ bàn phím
        GỬI message đến server
    END WHILE
END CLIENT


THREAD receive_message():
    WHILE True DO
        NHẬN message từ server
        HIỂN THỊ message lên màn hình
    END WHILE
END THREAD
