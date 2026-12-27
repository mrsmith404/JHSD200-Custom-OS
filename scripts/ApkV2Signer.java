import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.cert.Certificate;
import java.util.Arrays;

/** Minimal AOSP APK Signature Scheme v2 signer (RSA-SHA256 / 0x0103). */
public class ApkV2Signer {
    private static final int CHUNK_SIZE = 1024 * 1024;
    private static final int SIG_ALGO_RSA_PKCS1_V15_SHA256 = 0x0103;
    private static final int APK_SIG_BLOCK_V2_ID = 0x7109871a;
    private static final int VERITY_PADDING_BLOCK_ID = 0x42726577;
    private static final byte[] MAGIC = "APK Sig Block 42".getBytes(StandardCharsets.US_ASCII);

    private static byte[] u32le(int v) {
        return ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(v).array();
    }

    private static byte[] u64le(long v) {
        return ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).putLong(v).array();
    }

    private static byte[] lenPrefixed32(byte[] data) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream(4 + data.length);
        out.write(u32le(data.length));
        out.write(data);
        return out.toByteArray();
    }

    private static int findEocd(byte[] apk) {
        int min = Math.max(0, apk.length - 65557);
        for (int i = apk.length - 22; i >= min; i--) {
            if (apk[i] == 0x50 && apk[i + 1] == 0x4b && apk[i + 2] == 0x05 && apk[i + 3] == 0x06) {
                int commentLen = ByteBuffer.wrap(apk, i + 20, 2).order(ByteOrder.LITTLE_ENDIAN).getShort() & 0xffff;
                if (i + 22 + commentLen == apk.length) {
                    return i;
                }
            }
        }
        throw new IllegalArgumentException("ZIP EOCD not found");
    }

    private static int countChunks(int len) {
        return (len == 0) ? 0 : (len + CHUNK_SIZE - 1) / CHUNK_SIZE;
    }

    private static void digestSection(byte[] buf, int off, int len, ByteArrayOutputStream chunkDigests) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        int end = off + len;
        for (int pos = off; pos < end; pos += CHUNK_SIZE) {
            int sz = Math.min(CHUNK_SIZE, end - pos);
            md.reset();
            md.update((byte) 0xa5);
            md.update(u32le(sz));
            md.update(buf, pos, sz);
            chunkDigests.write(md.digest());
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 5) {
            System.err.println("Usage: ApkV2Signer <in.apk> <out.apk> <keystore.jks> <pass> <alias>");
            System.exit(2);
        }
        String inPath = args[0], outPath = args[1], ksPath = args[2], pass = args[3], alias = args[4];

        byte[] apk;
        try (FileInputStream fis = new FileInputStream(inPath)) {
            apk = fis.readAllBytes();
        }
        int eocdOff = findEocd(apk);
        ByteBuffer eocdBuf = ByteBuffer.wrap(apk, eocdOff, apk.length - eocdOff).slice().order(ByteOrder.LITTLE_ENDIAN);
        int cdSize = eocdBuf.getInt(12);
        int cdOff = eocdBuf.getInt(16);
        if (cdOff < 0 || cdOff + cdSize > eocdOff) {
            throw new IllegalArgumentException("Invalid CD bounds");
        }

        // Strip any existing APK Signing Block if present
        int contentEnd = cdOff;
        if (cdOff >= 24 && Arrays.equals(Arrays.copyOfRange(apk, cdOff - 16, cdOff), MAGIC)) {
            long oldFooterSize = ByteBuffer.wrap(apk, cdOff - 24, 8).order(ByteOrder.LITTLE_ENDIAN).getLong();
            contentEnd = (int) (cdOff - 8 - oldFooterSize);
        }

        byte[] contents = Arrays.copyOfRange(apk, 0, contentEnd);
        byte[] cd = Arrays.copyOfRange(apk, cdOff, eocdOff);
        byte[] eocd = Arrays.copyOfRange(apk, eocdOff, apk.length);

        // Compute chunked SHA-256 over [contents, CD, EOCD-with-cdOff=contentEnd]
        byte[] eocdForHash = Arrays.copyOf(eocd, eocd.length);
        ByteBuffer.wrap(eocdForHash).order(ByteOrder.LITTLE_ENDIAN).putInt(16, contentEnd);

        int totalChunks = countChunks(contents.length) + countChunks(cd.length) + countChunks(eocdForHash.length);
        ByteArrayOutputStream allChunkDigests = new ByteArrayOutputStream(totalChunks * 32);
        digestSection(contents, 0, contents.length, allChunkDigests);
        digestSection(cd, 0, cd.length, allChunkDigests);
        digestSection(eocdForHash, 0, eocdForHash.length, allChunkDigests);

        MessageDigest topMd = MessageDigest.getInstance("SHA-256");
        topMd.update((byte) 0x5a);
        topMd.update(u32le(totalChunks));
        topMd.update(allChunkDigests.toByteArray());
        byte[] contentDigest = topMd.digest();

        // Load key & certificate from JKS
        KeyStore ks = KeyStore.getInstance("JKS");
        char[] pw = pass.toCharArray();
        try (FileInputStream kfs = new FileInputStream(ksPath)) {
            ks.load(kfs, pw);
        }
        PrivateKey privKey = (PrivateKey) ks.getKey(alias, pw);
        Certificate cert = ks.getCertificate(alias);
        byte[] certDer = cert.getEncoded();

        // digests = [lenPrefixed32(u32(algo) + lenPrefixed32(contentDigest))]
        ByteArrayOutputStream digestEntry = new ByteArrayOutputStream();
        digestEntry.write(u32le(SIG_ALGO_RSA_PKCS1_V15_SHA256));
        digestEntry.write(lenPrefixed32(contentDigest));
        byte[] digestsList = lenPrefixed32(digestEntry.toByteArray());

        // certificates = [lenPrefixed32(certDer)]
        byte[] certsList = lenPrefixed32(certDer);

        // signedData = lenPrefixed32(digestsList) + lenPrefixed32(certsList) + lenPrefixed32(empty) + u32(0)
        ByteArrayOutputStream signedDataOut = new ByteArrayOutputStream();
        signedDataOut.write(lenPrefixed32(digestsList));
        signedDataOut.write(lenPrefixed32(certsList));
        signedDataOut.write(u32le(0)); // additionalAttributes len = 0
        signedDataOut.write(u32le(0)); // reserved uint32 per AOSP apksig v2
        byte[] signedData = signedDataOut.toByteArray();

        // Sign signedData
        Signature signerAlg = Signature.getInstance("SHA256withRSA");
        signerAlg.initSign(privKey);
        signerAlg.update(signedData);
        byte[] rawSig = signerAlg.sign();

        ByteArrayOutputStream sigEntry = new ByteArrayOutputStream();
        sigEntry.write(u32le(SIG_ALGO_RSA_PKCS1_V15_SHA256));
        sigEntry.write(lenPrefixed32(rawSig));
        byte[] sigsList = lenPrefixed32(sigEntry.toByteArray());

        ByteArrayOutputStream pubKeyOut = new ByteArrayOutputStream();
        byte[] spki = cert.getPublicKey().getEncoded();
        pubKeyOut.write(spki);

        ByteArrayOutputStream signerOut = new ByteArrayOutputStream();
        signerOut.write(lenPrefixed32(signedData));
        signerOut.write(lenPrefixed32(sigsList));
        signerOut.write(lenPrefixed32(pubKeyOut.toByteArray()));
        byte[] signerBytes = lenPrefixed32(signerOut.toByteArray());
        byte[] signersList = lenPrefixed32(signerBytes);

        // Build pair: u64(4 + len(signersList)) + u32(APK_SIG_BLOCK_V2_ID) + signersList
        ByteArrayOutputStream pairs = new ByteArrayOutputStream();
        pairs.write(u64le(4L + signersList.length));
        pairs.write(u32le(APK_SIG_BLOCK_V2_ID));
        pairs.write(signersList);

        // Pad total block to 4096-byte multiple if needed
        int unpaddedTotal = 8 + pairs.size() + 8 + 16;
        int rem = unpaddedTotal % 4096;
        if (rem != 0) {
            int padNeed = 4096 - rem;
            if (padNeed < 12) padNeed += 4096;
            int valLen = padNeed - 12; // 8(len) + 4(id) + valLen
            pairs.write(u64le(4L + valLen));
            pairs.write(u32le(VERITY_PADDING_BLOCK_ID));
            pairs.write(new byte[valLen]);
        }

        byte[] pairsBytes = pairs.toByteArray();
        long blockSizeField = pairsBytes.length + 8L + 16L; // excludes first 8 bytes, includes trailing u64 + magic
        int totalBlockSize = 8 + (int) blockSizeField;

        byte[] outEocd = Arrays.copyOf(eocd, eocd.length);
        ByteBuffer.wrap(outEocd).order(ByteOrder.LITTLE_ENDIAN).putInt(16, contentEnd + totalBlockSize);

        try (FileOutputStream fos = new FileOutputStream(outPath)) {
            fos.write(contents);
            fos.write(u64le(blockSizeField));
            fos.write(pairsBytes);
            fos.write(u64le(blockSizeField));
            fos.write(MAGIC);
            fos.write(cd);
            fos.write(outEocd);
        }
        System.out.println("Signed v2 cleanly: " + outPath + " (v2_block=" + totalBlockSize + " bytes)");
    }
}
