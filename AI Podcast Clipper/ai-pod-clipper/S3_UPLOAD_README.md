# S3 Direct Upload Integration for Large Files

This implementation allows users to upload large video files (up to 5GB) directly to Amazon S3, bypassing backend size limitations.

## How It Works

1. **Frontend requests a presigned URL** from the backend
2. **Backend generates S3 presigned POST data** with credentials
3. **Frontend uploads directly to S3** using XMLHttpRequest with progress tracking
4. **Frontend notifies backend** when upload is complete
5. **Backend downloads from S3** for processing when needed

## Configuration Setup

### 1. Install Required Package

```bash
pip install boto3==1.28.0
```

Or add to your requirements.txt:
```
boto3>=1.28.0
```

### 2. Set Environment Variables

Create or update your `.env` file with AWS credentials:

```
# OpenAI API key
OPENAI_API_KEY=your_openai_api_key_here

# AWS S3 Configuration
AWS_ACCESS_KEY_ID=your_aws_access_key_id
AWS_SECRET_ACCESS_KEY=your_aws_secret_access_key
AWS_REGION=us-east-1
S3_BUCKET=your-s3-bucket-name
```

### 3. Create S3 Bucket with CORS Configuration

1. Create an S3 bucket in the AWS console
2. Set the following CORS configuration in the bucket permissions:

```json
[
    {
        "AllowedHeaders": [
            "*"
        ],
        "AllowedMethods": [
            "PUT",
            "POST",
            "GET"
        ],
        "AllowedOrigins": [
            "*"
        ],
        "ExposeHeaders": []
    }
]
```

For production, restrict AllowedOrigins to your domain.

### 4. Set Proper IAM Permissions

Ensure your IAM user has proper permissions:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:PutObject",
                "s3:GetObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::your-s3-bucket-name",
                "arn:aws:s3:::your-s3-bucket-name/*"
            ]
        }
    ]
}
```

## Usage

1. Toggle "Use S3 for large files" in the upload section
2. Select a file to upload
3. The file will be uploaded directly to S3 with progress tracking
4. Process the file as normal once upload is complete

## Security Considerations

- The presigned URLs expire after 1 hour
- Each upload gets a unique ID and path in S3
- Restrict S3 bucket permissions to only the necessary actions
- In production, restrict CORS to your specific domains 