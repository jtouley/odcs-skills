CREATE TABLE room_nights (
    booking_ref   VARCHAR(12)   NOT NULL,
    night         DATE          NOT NULL,
    room_id       INTEGER       NOT NULL REFERENCES rooms (room_id),
    guest_email   VARCHAR(255),
    rate_plan     CHAR(2)       NOT NULL,
    channel       VARCHAR(3)    NOT NULL CHECK (channel IN ('WEB', 'OTA', 'TEL')),
    net_amt       NUMERIC(10,2) NOT NULL,
    cancelled_at  TIMESTAMPTZ,
    PRIMARY KEY (booking_ref, night)
);

CREATE TABLE rooms (
    room_id    INTEGER      PRIMARY KEY,
    room_type  VARCHAR(20)  NOT NULL,
    max_guests SMALLINT     NOT NULL
);
