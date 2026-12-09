# Volumetric Rubik's Cube Encryption for 16-bit DICOM Images

Research prototype that encrypts a volume of consecutive CT or MRI slices as one object (4x4x4 unit cube moves, cube shuffle, key-dependent S-box diffusion, two rounds), protects DICOM headers with AES-256-GCM and the volume with an HMAC-SHA256 tag, and evaluates security with statistical, differential, key, robustness and machine-learning tests.

Passing the tests shows that the implementation works as designed. It is not a proof of cryptographic security.

Installation: see INSTALL_GUIDE.docx (or QUICKSTART.md). Folders: src (code), experiments (E1 to E8 scripts), results (result tables), figures, data (images used), demo (synthetic test series), gallery (image previews). Licences and citations of the images: DATA_LICENSE.md.
