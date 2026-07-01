-- Dev bootstrap: Cdr + Sms tables aligned with SQLAlchemy ORM (non-partitioned).
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF OBJECT_ID('dbo.Cdr', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Cdr (
        CdrId BIGINT NOT NULL IDENTITY(1,1) PRIMARY KEY,
        TenantId INT NOT NULL,
        CallId NVARCHAR(200) NOT NULL,
        ExternalId NVARCHAR(200) NULL,
        ImportBatchId BIGINT NULL,
        SourceSystem NVARCHAR(100) NOT NULL,
        CallerNumber NVARCHAR(50) NOT NULL,
        ReceiverNumber NVARCHAR(50) NOT NULL,
        CallerPhoneId BIGINT NOT NULL,
        ReceiverPhoneId BIGINT NOT NULL,
        StartTime DATETIME2(3) NOT NULL,
        EndTime DATETIME2(3) NULL,
        DurationSeconds INT NOT NULL CONSTRAINT DF_Cdr_Duration DEFAULT (0),
        CallDirection NVARCHAR(10) NOT NULL,
        CallType NVARCHAR(30) NULL,
        CallResult NVARCHAR(50) NULL,
        ReleaseCause NVARCHAR(50) NULL,
        TerminationReason NVARCHAR(100) NULL,
        IMSI NVARCHAR(20) NULL,
        IMEI NVARCHAR(20) NULL,
        MSISDN NVARCHAR(20) NULL,
        CellId NVARCHAR(50) NULL,
        LacTac NVARCHAR(50) NULL,
        MCC NVARCHAR(3) NULL,
        MNC NVARCHAR(3) NULL,
        Operator NVARCHAR(100) NULL,
        NetworkTechnology NVARCHAR(10) NULL,
        RoamingFlag BIT NOT NULL CONSTRAINT DF_Cdr_Roaming DEFAULT (0),
        InternationalFlag BIT NOT NULL CONSTRAINT DF_Cdr_Intl DEFAULT (0),
        OriginCountry NVARCHAR(3) NULL,
        DestinationCountry NVARCHAR(3) NULL,
        Latitude DECIMAL(10,7) NULL,
        Longitude DECIMAL(10,7) NULL,
        SwitchId NVARCHAR(50) NULL,
        GatewayId NVARCHAR(50) NULL,
        RouteId NVARCHAR(50) NULL,
        TrunkId NVARCHAR(50) NULL,
        CostAmount DECIMAL(18,4) NULL,
        CurrencyCode NVARCHAR(3) NULL,
        RecordHash VARBINARY(32) NOT NULL,
        ExtendedAttributes NVARCHAR(MAX) NULL,
        CreatedAtUtc DATETIME2(3) NOT NULL CONSTRAINT DF_Cdr_Created DEFAULT (SYSUTCDATETIME()),
        UpdatedAtUtc DATETIME2(3) NOT NULL CONSTRAINT DF_Cdr_Updated DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT FK_Cdr_Tenant FOREIGN KEY (TenantId) REFERENCES dbo.Tenants (TenantId),
        CONSTRAINT FK_Cdr_Import FOREIGN KEY (ImportBatchId) REFERENCES dbo.ImportJobs (ImportJobId),
        CONSTRAINT FK_Cdr_Caller FOREIGN KEY (CallerPhoneId) REFERENCES dbo.Phones (PhoneId),
        CONSTRAINT FK_Cdr_Receiver FOREIGN KEY (ReceiverPhoneId) REFERENCES dbo.Phones (PhoneId)
    );
    CREATE INDEX IX_Cdr_TenantId ON dbo.Cdr (TenantId);
END
GO

IF OBJECT_ID('dbo.Sms', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Sms (
        SmsId BIGINT NOT NULL IDENTITY(1,1) PRIMARY KEY,
        TenantId INT NOT NULL,
        ExternalId NVARCHAR(200) NULL,
        ConversationId NVARCHAR(200) NULL,
        ImportBatchId BIGINT NULL,
        SourceSystem NVARCHAR(100) NOT NULL,
        SenderNumber NVARCHAR(50) NOT NULL,
        RecipientNumber NVARCHAR(50) NOT NULL,
        SenderPhoneId BIGINT NOT NULL,
        RecipientPhoneId BIGINT NOT NULL,
        MessageDirection NVARCHAR(10) NOT NULL,
        SentDateTime DATETIME2(3) NOT NULL,
        DeliveredDateTime DATETIME2(3) NULL,
        DeliveryStatus NVARCHAR(30) NULL,
        MessageBody NVARCHAR(MAX) NULL,
        BodyHash VARBINARY(32) NOT NULL,
        IsBodyEncrypted BIT NOT NULL CONSTRAINT DF_Sms_Encrypted DEFAULT (0),
        CharacterCount INT NOT NULL CONSTRAINT DF_Sms_Chars DEFAULT (0),
        SegmentCount SMALLINT NOT NULL CONSTRAINT DF_Sms_Segments DEFAULT (1),
        LanguageCode NVARCHAR(10) NULL,
        RecordHash VARBINARY(32) NOT NULL,
        ExtendedAttributes NVARCHAR(MAX) NULL,
        CreatedAtUtc DATETIME2(3) NOT NULL CONSTRAINT DF_Sms_Created DEFAULT (SYSUTCDATETIME()),
        UpdatedAtUtc DATETIME2(3) NOT NULL CONSTRAINT DF_Sms_Updated DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT FK_Sms_Tenant FOREIGN KEY (TenantId) REFERENCES dbo.Tenants (TenantId),
        CONSTRAINT FK_Sms_Import FOREIGN KEY (ImportBatchId) REFERENCES dbo.ImportJobs (ImportJobId),
        CONSTRAINT FK_Sms_Sender FOREIGN KEY (SenderPhoneId) REFERENCES dbo.Phones (PhoneId),
        CONSTRAINT FK_Sms_Recipient FOREIGN KEY (RecipientPhoneId) REFERENCES dbo.Phones (PhoneId)
    );
    CREATE INDEX IX_Sms_TenantId ON dbo.Sms (TenantId);
END
GO
