BEGIN SERVER
    CREATE socket server (IPv4, TCP)
    BIND socket đến (host, port)
    LISTEN cho nhiều kết nối
    
    WHILE True DO
        ACCEPT kết nối từ client
        TẠO một thread mới để xử lý client
    END WHILE
END SERVER


THREAD handle_client(client_socket):
    WHILE client còn kết nối DO
        NHẬN message từ client_socket
        IF message rỗng THEN
            NGẮT kết nối
            BREAK
        END IF
        GỬI message tới tất cả client khác
    END WHILE
    ĐÓNG client_socket
END THREAD
