package com.example.awsexamples;

import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedGetObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedPutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;

import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.List;
import java.util.stream.Collectors;

/**
 * S3Operations — AWS S3 SDK v2 operations with CodeWhisperer-friendly patterns.
 *
 * <p>Each method is documented with purpose, parameters, and usage examples.
 * CodeWhisperer generates better completions when you write descriptive Javadoc
 * before the method signature.
 *
 * <p>Dependencies (Maven):
 * <pre>
 * &lt;dependency&gt;
 *   &lt;groupId&gt;software.amazon.awssdk&lt;/groupId&gt;
 *   &lt;artifactId&gt;s3&lt;/artifactId&gt;
 *   &lt;version&gt;2.25.0&lt;/version&gt;
 * &lt;/dependency&gt;
 * </pre>
 */
public class S3Operations {

    private final S3Client s3Client;
    private final S3Presigner presigner;

    /**
     * Create an S3Operations instance using the default credentials provider chain.
     * Credentials are resolved from: environment variables → ~/.aws/credentials → IAM role.
     *
     * @param region AWS region (e.g. Region.US_EAST_1)
     */
    public S3Operations(Region region) {
        this.s3Client = S3Client.builder()
                .region(region)
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();

        this.presigner = S3Presigner.builder()
                .region(region)
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Upload a file from a local path to S3
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * Upload a local file to S3, setting the content type automatically from the file extension.
     *
     * @param localFilePath absolute path to the local file (e.g. "/tmp/report.pdf")
     * @param bucketName    target S3 bucket name
     * @param key           target S3 object key (e.g. "reports/2026/report.pdf")
     * @return S3 URI of the uploaded object: "s3://{bucket}/{key}"
     * @throws IOException if the local file cannot be read
     * @throws S3Exception if the upload fails (permissions, bucket not found, etc.)
     *
     * <p>Example:
     * <pre>
     *   String uri = s3Ops.uploadFile("/tmp/invoice.pdf", "my-bucket", "invoices/inv-001.pdf");
     *   // → "s3://my-bucket/invoices/inv-001.pdf"
     * </pre>
     */
    public String uploadFile(String localFilePath, String bucketName, String key) throws IOException {
        Path path = Paths.get(localFilePath);
        if (!Files.exists(path)) {
            throw new IllegalArgumentException("File not found: " + localFilePath);
        }

        String contentType = Files.probeContentType(path);
        if (contentType == null) {
            contentType = "application/octet-stream";
        }

        PutObjectRequest request = PutObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .contentType(contentType)
                .build();

        s3Client.putObject(request, RequestBody.fromFile(path));
        return "s3://" + bucketName + "/" + key;
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Download an S3 object to a local file
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * Download an S3 object and save it to a local file path.
     * Creates parent directories if they do not exist.
     *
     * @param bucketName    source S3 bucket name
     * @param key           S3 object key to download
     * @param localFilePath destination local path (e.g. "/tmp/downloads/report.pdf")
     * @throws S3Exception      if the object does not exist (NoSuchKey) or access is denied
     * @throws IOException      if writing to localFilePath fails
     *
     * <p>Example:
     * <pre>
     *   s3Ops.downloadFile("my-bucket", "reports/report.pdf", "/tmp/report.pdf");
     * </pre>
     */
    public void downloadFile(String bucketName, String key, String localFilePath) throws IOException {
        Path destinationPath = Paths.get(localFilePath);
        Files.createDirectories(destinationPath.getParent());

        GetObjectRequest request = GetObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .build();

        try (ResponseInputStream<GetObjectResponse> responseStream = s3Client.getObject(request)) {
            Files.copy(responseStream, destinationPath,
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Generate a presigned GET URL for temporary read access
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * Generate a presigned URL that allows any bearer to download an S3 object
     * without AWS credentials, valid for the specified duration.
     *
     * @param bucketName  S3 bucket name
     * @param key         S3 object key
     * @param expiryMins  URL validity in minutes (max 10080 = 7 days)
     * @return HTTPS presigned URL
     *
     * <p>Example:
     * <pre>
     *   String url = s3Ops.generatePresignedGetUrl("my-bucket", "reports/report.pdf", 60);
     *   // Share url with a client — valid for 60 minutes
     * </pre>
     */
    public String generatePresignedGetUrl(String bucketName, String key, int expiryMins) {
        if (expiryMins < 1 || expiryMins > 10080) {
            throw new IllegalArgumentException("expiryMins must be between 1 and 10080");
        }

        GetObjectRequest getObjectRequest = GetObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .build();

        GetObjectPresignRequest presignRequest = GetObjectPresignRequest.builder()
                .signatureDuration(Duration.ofMinutes(expiryMins))
                .getObjectRequest(getObjectRequest)
                .build();

        PresignedGetObjectRequest presignedRequest = presigner.presignGetObject(presignRequest);
        return presignedRequest.url().toString();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Generate a presigned PUT URL for temporary upload access
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * Generate a presigned URL that allows a client to upload a file directly to S3
     * without AWS credentials.
     *
     * @param bucketName  S3 bucket name
     * @param key         Target S3 object key for the upload
     * @param expiryMins  URL validity in minutes
     * @param contentType Expected MIME type (e.g. "image/jpeg")
     * @return HTTPS presigned PUT URL
     *
     * <p>Example:
     * <pre>
     *   String uploadUrl = s3Ops.generatePresignedPutUrl("my-bucket", "uploads/photo.jpg", 15, "image/jpeg");
     *   // Client sends: PUT {uploadUrl} with Content-Type: image/jpeg
     * </pre>
     */
    public String generatePresignedPutUrl(String bucketName, String key, int expiryMins, String contentType) {
        PutObjectRequest putObjectRequest = PutObjectRequest.builder()
                .bucket(bucketName)
                .key(key)
                .contentType(contentType)
                .build();

        PutObjectPresignRequest presignRequest = PutObjectPresignRequest.builder()
                .signatureDuration(Duration.ofMinutes(expiryMins))
                .putObjectRequest(putObjectRequest)
                .build();

        PresignedPutObjectRequest presignedRequest = presigner.presignPutObject(presignRequest);
        return presignedRequest.url().toString();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // List all object keys under an S3 prefix (handles pagination)
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * List all S3 object keys under a given prefix, automatically handling pagination.
     *
     * @param bucketName S3 bucket name
     * @param prefix     Key prefix to filter (e.g. "reports/2026/")
     * @return List of S3 object key strings
     *
     * <p>Example:
     * <pre>
     *   List&lt;String&gt; keys = s3Ops.listObjectKeys("my-bucket", "reports/2026/");
     *   keys.forEach(System.out::println);
     * </pre>
     */
    public List<String> listObjectKeys(String bucketName, String prefix) {
        ListObjectsV2Request request = ListObjectsV2Request.builder()
                .bucket(bucketName)
                .prefix(prefix)
                .build();

        return s3Client.listObjectsV2Paginator(request)
                .stream()
                .flatMap(page -> page.contents().stream())
                .map(S3Object::key)
                .collect(Collectors.toList());
    }

    /**
     * Close the underlying S3 client and presigner. Call when done.
     */
    public void close() {
        s3Client.close();
        presigner.close();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Main — demonstration
    // ─────────────────────────────────────────────────────────────────────────

    public static void main(String[] args) throws IOException {
        S3Operations s3Ops = new S3Operations(Region.US_EAST_1);

        String bucket = System.getenv().getOrDefault("S3_BUCKET", "my-demo-bucket");
        String key    = "examples/hello.txt";

        // Create a temp file to upload
        Path tempFile = Files.createTempFile("s3-demo", ".txt");
        Files.writeString(tempFile, "Hello from AWS SDK v2!");

        // Upload
        String uri = s3Ops.uploadFile(tempFile.toString(), bucket, key);
        System.out.println("Uploaded: " + uri);

        // Presigned GET URL
        String downloadUrl = s3Ops.generatePresignedGetUrl(bucket, key, 30);
        System.out.println("Download URL (30 min): " + downloadUrl);

        // List objects
        List<String> keys = s3Ops.listObjectKeys(bucket, "examples/");
        System.out.println("Objects in examples/: " + keys);

        // Cleanup
        Files.deleteIfExists(tempFile);
        s3Ops.close();
    }
}
