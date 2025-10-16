import boto3
import os
import logging
from botocore.exceptions import ClientError
from pathlib import Path
import uuid
import sys

# Import configuration
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import settings

logger = logging.getLogger(__name__)

class S3Client:
    def __init__(self):
        if not all([settings.AWS_ACCESS_KEY_ID, settings.AWS_SECRET_ACCESS_KEY, settings.S3_BUCKET]):
            logger.warning("Missing S3 credentials. Direct upload functionality will not be available.")
            self.available = False
            return
            
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION
        )
        self.bucket = settings.S3_BUCKET
        self.available = True
    
    def generate_presigned_post(self, video_id, filename, content_type="video/mp4"):
        """
        Generate a presigned POST URL for S3 upload.
        
        Returns:
            dict: containing url and fields needed for the POST request
        """
        if not self.available:
            return None
            
        try:
            # Define a unique key (path) for the file
            s3_key = f"{settings.S3_UPLOAD_PREFIX}{video_id}/{filename}"
            
            # Generate the presigned post data
            presigned_post = self.s3_client.generate_presigned_post(
                Bucket=self.bucket,
                Key=s3_key,
                Fields={
                    "Content-Type": content_type,
                    "x-amz-meta-uploader": "podcast-clipper",
                    "x-amz-meta-video-id": video_id
                },
                Conditions=[
                    ["content-length-range", 1, 5368709120],  # 5GB max
                    ["starts-with", "$Content-Type", ""],
                    ["starts-with", "$x-amz-meta-uploader", ""],
                    ["starts-with", "$x-amz-meta-video-id", ""]
                ],
                ExpiresIn=3600  # 1 hour
            )
            
            if not presigned_post:
                logger.error("Failed to generate presigned post data")
                return None
                
            return {
                "url": presigned_post["url"],
                "fields": presigned_post["fields"],
                "s3_key": s3_key
            }
            
        except Exception as e:
            logger.error(f"Error generating presigned URL: {str(e)}")
            return None
            
    def download_from_s3(self, s3_key, local_path):
        """
        Download a file from S3 to a local path.
        
        Args:
            s3_key: The S3 key (path in bucket)
            local_path: Local path to save the file
            
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.available:
            return False
            
        try:
            # Create local directory if it doesn't exist
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            
            # Download the file
            self.s3_client.download_file(
                Bucket=self.bucket,
                Key=s3_key,
                Filename=local_path
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Error downloading file from S3: {str(e)}")
            return False
            
    def generate_presigned_url(self, s3_key, expires_in=3600):
        """
        Generate a presigned URL for accessing an S3 object.
        
        Args:
            s3_key: The S3 key (path in bucket)
            expires_in: Expiration time in seconds
            
        Returns:
            str: Presigned URL or None if failed
        """
        if not self.available:
            return None
            
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket,
                    'Key': s3_key
                },
                ExpiresIn=expires_in
            )
            
            return url
            
        except Exception as e:
            logger.error(f"Error generating presigned URL: {str(e)}")
            return None
            
    def get_object_url(self, s3_key):
        """
        Get the public URL for an S3 object.
        
        Args:
            s3_key: The S3 key (path in bucket)
            
        Returns:
            str: S3 URL
        """
        return f"https://{self.bucket}.s3.{settings.AWS_REGION}.amazonaws.com/{s3_key}"

# Initialize the S3 client
s3_client = S3Client() 