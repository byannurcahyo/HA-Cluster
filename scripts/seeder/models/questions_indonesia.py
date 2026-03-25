"""Generate TCExam question and answer records using Faker - Indonesian version.

Data dummy untuk soal jaringan komputer tingkat SMK dalam Bahasa Indonesia.
"""

import random
from typing import Any

# Soal pilihan ganda jaringan komputer untuk SMK
NETWORKING_QUESTIONS = [
    # Topologi Jaringan
    {
        "question": "Topologi jaringan yang menghubungkan semua komputer ke satu kabel utama disebut?",
        "answers": [
            ("Topologi Bus", True),
            ("Topologi Star", False),
            ("Topologi Ring", False),
            ("Topologi Mesh", False),
        ],
        "explanation": "Topologi Bus menggunakan satu kabel utama (backbone) dimana semua komputer terhubung ke kabel tersebut."
    },
    {
        "question": "Kelebihan utama dari topologi Star adalah?",
        "answers": [
            ("Jika satu node rusak, jaringan tetap berfungsi", True),
            ("Biaya instalasi paling murah", False),
            ("Kecepatan transfer data paling tinggi", False),
            ("Tidak memerlukan switch atau hub", False),
        ],
        "explanation": "Pada topologi Star, kerusakan pada satu node tidak mempengaruhi node lainnya karena setiap node terhubung langsung ke pusat (switch/hub)."
    },
    {
        "question": "Pada topologi Ring, data bergerak dalam arah?",
        "answers": [
            ("Satu arah (searah jarum jam atau berlawanan)", True),
            ("Dua arah bolak-balik", False),
            ("Acak sesuai kebutuhan", False),
            ("Dari pusat ke semua node", False),
        ],
        "explanation": "Data pada topologi Ring bergerak satu arah membentuk lingkaran, biasanya menggunakan token passing."
    },
    
    # Model OSI Layer
    {
        "question": "Layer OSI yang bertanggung jawab untuk pengalamatan logis (IP Address) adalah?",
        "answers": [
            ("Network Layer", True),
            ("Data Link Layer", False),
            ("Transport Layer", False),
            ("Session Layer", False),
        ],
        "explanation": "Network Layer (Layer 3) menangani pengalamatan logis seperti IP Address dan routing paket data."
    },
    {
        "question": "Protokol yang bekerja pada Transport Layer adalah?",
        "answers": [
            ("TCP dan UDP", True),
            ("HTTP dan HTTPS", False),
            ("IP dan ICMP", False),
            ("Ethernet dan WiFi", False),
        ],
        "explanation": "TCP (Transmission Control Protocol) dan UDP (User Datagram Protocol) bekerja pada Transport Layer (Layer 4) untuk pengiriman data."
    },
    {
        "question": "Layer OSI yang mengubah data menjadi sinyal elektrik atau optik adalah?",
        "answers": [
            ("Physical Layer", True),
            ("Data Link Layer", False),
            ("Network Layer", False),
            ("Application Layer", False),
        ],
        "explanation": "Physical Layer (Layer 1) bertanggung jawab mengubah data digital menjadi sinyal fisik (elektrik, cahaya, atau radio)."
    },
    
    # IP Address & Subnetting
    {
        "question": "IP Address kelas C memiliki subnet mask default?",
        "answers": [
            ("255.255.255.0", True),
            ("255.255.0.0", False),
            ("255.0.0.0", False),
            ("255.255.255.128", False),
        ],
        "explanation": "IP Address kelas C memiliki subnet mask default 255.255.255.0 atau /24 dalam notasi CIDR."
    },
    {
        "question": "IP Address 192.168.1.0 termasuk dalam kelas?",
        "answers": [
            ("Kelas C", True),
            ("Kelas A", False),
            ("Kelas B", False),
            ("Kelas D", False),
        ],
        "explanation": "IP Address yang dimulai dengan 192 termasuk dalam range kelas C (192.0.0.0 - 223.255.255.255)."
    },
    {
        "question": "Jumlah host yang dapat digunakan pada subnet 192.168.1.0/24 adalah?",
        "answers": [
            ("254 host", True),
            ("256 host", False),
            ("255 host", False),
            ("253 host", False),
        ],
        "explanation": "Subnet /24 memiliki 256 alamat IP, dikurangi 2 (network address dan broadcast address) = 254 host yang dapat digunakan."
    },
    {
        "question": "IP Address yang digunakan untuk loopback adalah?",
        "answers": [
            ("127.0.0.1", True),
            ("192.168.1.1", False),
            ("10.0.0.1", False),
            ("172.16.0.1", False),
        ],
        "explanation": "127.0.0.1 (localhost) digunakan untuk loopback testing, merujuk pada komputer itu sendiri."
    },
    
    # Perangkat Jaringan
    {
        "question": "Perangkat yang berfungsi menghubungkan dua atau lebih jaringan yang berbeda disebut?",
        "answers": [
            ("Router", True),
            ("Switch", False),
            ("Hub", False),
            ("Repeater", False),
        ],
        "explanation": "Router adalah perangkat Layer 3 yang menghubungkan dan merouting paket antar jaringan berbeda."
    },
    {
        "question": "Perbedaan utama antara Switch dan Hub adalah?",
        "answers": [
            ("Switch mengirim data hanya ke tujuan, Hub ke semua port", True),
            ("Switch lebih murah daripada Hub", False),
            ("Hub lebih cepat daripada Switch", False),
            ("Switch hanya untuk jaringan kecil", False),
        ],
        "explanation": "Switch (Layer 2) mengirim data hanya ke port tujuan berdasarkan MAC address, sedangkan Hub (Layer 1) broadcast ke semua port."
    },
    {
        "question": "Fungsi Access Point dalam jaringan adalah?",
        "answers": [
            ("Menghubungkan perangkat wireless ke jaringan kabel", True),
            ("Menguatkan sinyal kabel jaringan", False),
            ("Menghubungkan dua jaringan berbeda", False),
            ("Menyaring paket data berbahaya", False),
        ],
        "explanation": "Access Point (AP) berfungsi sebagai jembatan antara perangkat wireless (WiFi) dengan jaringan kabel (LAN)."
    },
    
    # Kabel & Media Transmisi
    {
        "question": "Kabel jaringan yang paling umum digunakan untuk LAN adalah?",
        "answers": [
            ("UTP (Unshielded Twisted Pair)", True),
            ("Coaxial", False),
            ("Fiber Optic", False),
            ("Serial", False),
        ],
        "explanation": "Kabel UTP kategori 5e atau 6 adalah kabel yang paling umum dan ekonomis untuk jaringan LAN."
    },
    {
        "question": "Susunan kabel straight-through digunakan untuk menghubungkan?",
        "answers": [
            ("Komputer ke Switch/Hub", True),
            ("Komputer ke Komputer", False),
            ("Switch ke Switch", False),
            ("Router ke Router", False),
        ],
        "explanation": "Kabel straight-through menghubungkan perangkat berbeda jenis (DTE ke DCE) seperti komputer ke switch."
    },
    {
        "question": "Kecepatan maksimal standar Ethernet 100BASE-TX adalah?",
        "answers": [
            ("100 Mbps", True),
            ("10 Mbps", False),
            ("1 Gbps", False),
            ("10 Gbps", False),
        ],
        "explanation": "100BASE-TX adalah standar Fast Ethernet dengan kecepatan maksimal 100 Megabit per second."
    },
    
    # Protokol Jaringan
    {
        "question": "Protokol yang digunakan untuk mengirim email adalah?",
        "answers": [
            ("SMTP (Simple Mail Transfer Protocol)", True),
            ("HTTP (Hypertext Transfer Protocol)", False),
            ("FTP (File Transfer Protocol)", False),
            ("DNS (Domain Name System)", False),
        ],
        "explanation": "SMTP adalah protokol standar untuk mengirim email dari client ke server atau antar server email."
    },
    {
        "question": "Port default yang digunakan oleh HTTP adalah?",
        "answers": [
            ("80", True),
            ("443", False),
            ("21", False),
            ("25", False),
        ],
        "explanation": "HTTP menggunakan port 80 secara default, sedangkan HTTPS menggunakan port 443."
    },
    {
        "question": "Protokol yang digunakan untuk mentransfer file antar komputer adalah?",
        "answers": [
            ("FTP (File Transfer Protocol)", True),
            ("SMTP (Simple Mail Transfer Protocol)", False),
            ("SNMP (Simple Network Management Protocol)", False),
            ("DHCP (Dynamic Host Configuration Protocol)", False),
        ],
        "explanation": "FTP adalah protokol standar untuk transfer file dengan port default 20 (data) dan 21 (kontrol)."
    },
    {
        "question": "Fungsi utama DNS (Domain Name System) adalah?",
        "answers": [
            ("Mengubah nama domain menjadi IP Address", True),
            ("Memberikan IP Address secara otomatis", False),
            ("Mengirim dan menerima email", False),
            ("Mengamankan koneksi internet", False),
        ],
        "explanation": "DNS menerjemahkan nama domain (contoh: google.com) menjadi alamat IP yang dapat diakses oleh komputer."
    },
    {
        "question": "DHCP berfungsi untuk?",
        "answers": [
            ("Memberikan IP Address secara otomatis ke client", True),
            ("Menerjemahkan nama domain ke IP", False),
            ("Mengamankan transfer data", False),
            ("Mengirim email", False),
        ],
        "explanation": "DHCP (Dynamic Host Configuration Protocol) secara otomatis memberikan konfigurasi IP ke perangkat di jaringan."
    },
    
    # Keamanan Jaringan
    {
        "question": "Firewall bekerja pada layer OSI?",
        "answers": [
            ("Network Layer dan Transport Layer", True),
            ("Physical Layer dan Data Link Layer", False),
            ("Session Layer dan Presentation Layer", False),
            ("Hanya di Application Layer", False),
        ],
        "explanation": "Firewall umumnya bekerja di Network Layer (Layer 3) dan Transport Layer (Layer 4) untuk filtering paket berdasarkan IP dan port."
    },
    {
        "question": "Enkripsi yang digunakan pada WPA2 untuk keamanan WiFi adalah?",
        "answers": [
            ("AES (Advanced Encryption Standard)", True),
            ("DES (Data Encryption Standard)", False),
            ("RC4", False),
            ("MD5", False),
        ],
        "explanation": "WPA2 menggunakan enkripsi AES yang lebih kuat dan aman dibandingkan WEP atau WPA."
    },
    {
        "question": "Serangan yang bertujuan membanjiri server dengan request hingga down disebut?",
        "answers": [
            ("DDoS (Distributed Denial of Service)", True),
            ("Phishing", False),
            ("SQL Injection", False),
            ("Man in the Middle", False),
        ],
        "explanation": "DDoS attack menggunakan banyak komputer untuk membanjiri target dengan traffic hingga layanan tidak dapat diakses."
    },
    
    # Troubleshooting
    {
        "question": "Command yang digunakan untuk memeriksa konektivitas jaringan adalah?",
        "answers": [
            ("ping", True),
            ("ipconfig", False),
            ("netstat", False),
            ("route", False),
        ],
        "explanation": "Perintah 'ping' mengirim paket ICMP Echo Request untuk menguji konektivitas dan latency ke host tujuan."
    },
    {
        "question": "Command untuk melihat konfigurasi IP Address di Windows adalah?",
        "answers": [
            ("ipconfig", True),
            ("ifconfig", False),
            ("ip addr", False),
            ("show ip", False),
        ],
        "explanation": "Perintah 'ipconfig' di Windows menampilkan konfigurasi IP Address, subnet mask, dan default gateway."
    },
    {
        "question": "Arti dari 'Request Timeout' saat melakukan ping adalah?",
        "answers": [
            ("Paket tidak sampai ke tujuan atau reply tidak kembali", True),
            ("IP Address tujuan salah", False),
            ("Kabel jaringan putus", False),
            ("DNS tidak berfungsi", False),
        ],
        "explanation": "'Request Timeout' berarti paket ping tidak mendapat balasan dalam waktu yang ditentukan, bisa karena firewall, routing, atau host down."
    },
    
    # Wireless Networking
    {
        "question": "Standar WiFi 802.11ac bekerja pada frekuensi?",
        "answers": [
            ("5 GHz", True),
            ("2.4 GHz", False),
            ("2.4 GHz dan 5 GHz", False),
            ("6 GHz", False),
        ],
        "explanation": "Standar 802.11ac (WiFi 5) bekerja hanya pada frekuensi 5 GHz dengan kecepatan transfer lebih tinggi."
    },
    {
        "question": "Channel yang tidak overlap pada WiFi 2.4 GHz adalah?",
        "answers": [
            ("Channel 1, 6, dan 11", True),
            ("Channel 1, 2, dan 3", False),
            ("Channel 5, 10, dan 15", False),
            ("Semua channel tidak overlap", False),
        ],
        "explanation": "Pada 2.4 GHz, channel 1, 6, dan 11 tidak saling tumpang tindih (non-overlapping) sehingga ideal untuk digunakan bersamaan."
    },
    
    # Cloud & Virtualization
    {
        "question": "Layanan cloud yang menyediakan infrastruktur (VM, storage) disebut?",
        "answers": [
            ("IaaS (Infrastructure as a Service)", True),
            ("PaaS (Platform as a Service)", False),
            ("SaaS (Software as a Service)", False),
            ("DaaS (Desktop as a Service)", False),
        ],
        "explanation": "IaaS menyediakan infrastruktur IT virtual seperti server, storage, dan networking. Contoh: AWS EC2, Google Compute Engine."
    },
    {
        "question": "Keuntungan menggunakan VLAN adalah?",
        "answers": [
            ("Segmentasi jaringan secara logis tanpa kabel terpisah", True),
            ("Meningkatkan kecepatan transfer data", False),
            ("Mengurangi jumlah perangkat jaringan", False),
            ("Menggantikan fungsi router", False),
        ],
        "explanation": "VLAN (Virtual LAN) memungkinkan segmentasi jaringan secara logis dalam satu switch fisik, meningkatkan keamanan dan efisiensi."
    },
    
    # Tambahan Topologi & Media Transmisi
    {
        "question": "Topologi yang memiliki redundansi tertinggi adalah?",
        "answers": [
            ("Topologi Mesh", True),
            ("Topologi Star", False),
            ("Topologi Bus", False),
            ("Topologi Tree", False),
        ],
        "explanation": "Topologi Mesh memiliki koneksi point-to-point ke setiap node, memberikan redundansi dan fault tolerance tertinggi."
    },
    {
        "question": "Kabel UTP kategori berapa yang mendukung kecepatan 10 Gbps?",
        "answers": [
            ("Cat 6a dan Cat 7", True),
            ("Cat 5 dan Cat 5e", False),
            ("Cat 3 dan Cat 4", False),
            ("Cat 6 saja", False),
        ],
        "explanation": "Cat 6a dan Cat 7 mendukung 10GBASE-T (10 Gbps) hingga jarak 100 meter."
    },
    {
        "question": "Mode fiber optic yang digunakan untuk jarak jauh (> 2 km) adalah?",
        "answers": [
            ("Single Mode", True),
            ("Multi Mode", False),
            ("Hybrid Mode", False),
            ("Duplex Mode", False),
        ],
        "explanation": "Single Mode fiber menggunakan core kecil (8-10 micron) dan laser, cocok untuk transmisi jarak jauh hingga puluhan kilometer."
    },
    {
        "question": "Perbedaan utama kabel straight-through dan crossover adalah?",
        "answers": [
            ("Urutan pin pada kedua ujung kabel", True),
            ("Panjang maksimal kabel", False),
            ("Jenis konektor yang digunakan", False),
            ("Kecepatan transfer data", False),
        ],
        "explanation": "Straight-through memiliki urutan pin sama di kedua ujung (T568A-T568A atau T568B-T568B), crossover berbeda (T568A-T568B)."
    },
    
    # Tambahan Routing & Switching
    {
        "question": "Routing protocol yang menggunakan distance-vector algorithm adalah?",
        "answers": [
            ("RIP (Routing Information Protocol)", True),
            ("OSPF (Open Shortest Path First)", False),
            ("BGP (Border Gateway Protocol)", False),
            ("IS-IS (Intermediate System to Intermediate System)", False),
        ],
        "explanation": "RIP menggunakan distance-vector algorithm dengan metric hop count (maksimal 15 hop)."
    },
    {
        "question": "OSPF termasuk dalam kategori routing protocol?",
        "answers": [
            ("Link-State Interior Gateway Protocol", True),
            ("Distance-Vector Protocol", False),
            ("Exterior Gateway Protocol", False),
            ("Hybrid Protocol", False),
        ],
        "explanation": "OSPF adalah link-state IGP yang menggunakan Dijkstra algorithm untuk menghitung shortest path."
    },
    {
        "question": "Port default untuk SSH adalah?",
        "answers": [
            ("22", True),
            ("23", False),
            ("80", False),
            ("443", False),
        ],
        "explanation": "SSH (Secure Shell) menggunakan port TCP 22 untuk koneksi remote yang aman."
    },
    {
        "question": "Fungsi utama VLAN Trunking Protocol (VTP) adalah?",
        "answers": [
            ("Sinkronisasi konfigurasi VLAN antar switch", True),
            ("Routing antar VLAN", False),
            ("Enkripsi traffic VLAN", False),
            ("Load balancing VLAN", False),
        ],
        "explanation": "VTP memungkinkan propagasi konfigurasi VLAN secara otomatis ke semua switch dalam domain yang sama."
    },
    
    # Tambahan Keamanan Jaringan
    {
        "question": "Serangan yang membanjiri server dengan request palsu disebut?",
        "answers": [
            ("DDoS (Distributed Denial of Service)", True),
            ("Phishing", False),
            ("SQL Injection", False),
            ("Man-in-the-Middle", False),
        ],
        "explanation": "DDoS attack membanjiri target dengan traffic dari banyak sumber, menyebabkan layanan tidak dapat diakses user legitimate."
    },
    {
        "question": "Enkripsi WPA3 menggunakan algoritma?",
        "answers": [
            ("AES-GCMP-256", True),
            ("TKIP", False),
            ("WEP-128", False),
            ("RC4", False),
        ],
        "explanation": "WPA3 menggunakan 256-bit Galois/Counter Mode Protocol (GCMP-256) untuk enkripsi yang lebih kuat dari WPA2."
    },
    {
        "question": "Port scanning adalah teknik untuk?",
        "answers": [
            ("Menemukan port terbuka pada target", True),
            ("Mengenkripsi data yang dikirim", False),
            ("Mempercepat koneksi jaringan", False),
            ("Memblokir akses unauthorized", False),
        ],
        "explanation": "Port scanning digunakan untuk identify port terbuka pada sistem, sering menjadi langkah awal serangan."
    },
    {
        "question": "Firewall bekerja pada layer OSI?",
        "answers": [
            ("Layer 3 (Network) dan Layer 4 (Transport)", True),
            ("Layer 1 (Physical) saja", False),
            ("Layer 7 (Application) saja", False),
            ("Layer 2 (Data Link) saja", False),
        ],
        "explanation": "Firewall tradisional bekerja di Layer 3-4, Next-Generation Firewall (NGFW) juga inspect Layer 7 (application)."
    },
    
    # Tambahan Troubleshooting & Monitoring
    {
        "question": "Perintah untuk melihat tabel routing di Windows adalah?",
        "answers": [
            ("route print", True),
            ("ipconfig /route", False),
            ("netstat -r", False),
            ("traceroute", False),
        ],
        "explanation": "Command 'route print' menampilkan routing table lengkap di Windows. Di Linux gunakan 'ip route' atau 'route -n'."
    },
    {
        "question": "Arti dari TTL (Time to Live) pada paket IP adalah?",
        "answers": [
            ("Jumlah hop maksimal sebelum paket di-drop", True),
            ("Waktu hidup paket dalam detik", False),
            ("Prioritas pengiriman paket", False),
            ("Ukuran maksimal paket", False),
        ],
        "explanation": "TTL adalah counter yang dikurangi 1 setiap melewati router. Jika mencapai 0, paket di-drop untuk mencegah routing loop."
    },
    {
        "question": "Tool untuk capture dan analyze network traffic adalah?",
        "answers": [
            ("Wireshark", True),
            ("PuTTY", False),
            ("FileZilla", False),
            ("Notepad++", False),
        ],
        "explanation": "Wireshark adalah network protocol analyzer yang capture dan display paket secara detail untuk troubleshooting."
    },
    {
        "question": "Perintah 'netstat -an' digunakan untuk?",
        "answers": [
            ("Melihat semua koneksi aktif dan listening port", True),
            ("Mengetes koneksi ke server", False),
            ("Menampilkan konfigurasi IP", False),
            ("Merestart network adapter", False),
        ],
        "explanation": "netstat -an menampilkan semua TCP/UDP connections dan listening ports dalam format numeric (tanpa resolve hostname)."
    },
    
    # Tambahan Protokol & Layanan
    {
        "question": "Protokol yang digunakan untuk sinkronisasi waktu di jaringan adalah?",
        "answers": [
            ("NTP (Network Time Protocol)", True),
            ("SNMP (Simple Network Management Protocol)", False),
            ("SMTP (Simple Mail Transfer Protocol)", False),
            ("RDP (Remote Desktop Protocol)", False),
        ],
        "explanation": "NTP digunakan untuk sinkronisasi clock komputer di jaringan, penting untuk logging dan security."
    },
    {
        "question": "Port default untuk RDP (Remote Desktop Protocol) adalah?",
        "answers": [
            ("3389", True),
            ("3306", False),
            ("5900", False),
            ("8080", False),
        ],
        "explanation": "RDP menggunakan TCP port 3389 untuk remote desktop connection ke Windows systems."
    },
    {
        "question": "SNMP digunakan untuk?",
        "answers": [
            ("Monitoring dan management perangkat jaringan", True),
            ("Transfer file antar server", False),
            ("Enkripsi komunikasi email", False),
            ("Remote login ke router", False),
        ],
        "explanation": "SNMP memungkinkan administrator untuk monitor performa, detect masalah, dan configure perangkat network secara remote."
    },
    {
        "question": "Perbedaan FTP dan SFTP adalah?",
        "answers": [
            ("SFTP terenkripsi menggunakan SSH, FTP tidak", True),
            ("SFTP lebih cepat dari FTP", False),
            ("FTP hanya untuk file kecil", False),
            ("SFTP hanya jalan di Linux", False),
        ],
        "explanation": "SFTP (SSH File Transfer Protocol) mengenkripsi data dan credentials, sedangkan FTP mengirim dalam plaintext."
    },
    
    # Tambahan Konsep Jaringan Modern
    {
        "question": "SDN (Software-Defined Networking) memisahkan?",
        "answers": [
            ("Control plane dan data plane", True),
            ("LAN dan WAN", False),
            ("IPv4 dan IPv6", False),
            ("Hardware dan software switch", False),
        ],
        "explanation": "SDN memisahkan control plane (routing decisions) dari data plane (packet forwarding), memungkinkan network programmability."
    },
    {
        "question": "Teknologi containerization yang populer untuk aplikasi adalah?",
        "answers": [
            ("Docker", True),
            ("VMware ESXi", False),
            ("Hyper-V", False),
            ("VirtualBox", False),
        ],
        "explanation": "Docker adalah platform containerization yang ringan, memungkinkan aplikasi berjalan konsisten di berbagai environment."
    },
    {
        "question": "Load balancer bekerja pada layer OSI?",
        "answers": [
            ("Layer 4 (Transport) atau Layer 7 (Application)", True),
            ("Layer 1 (Physical) saja", False),
            ("Layer 2 (Data Link) saja", False),
            ("Layer 3 (Network) saja", False),
        ],
        "explanation": "Layer 4 load balancer routing berdasarkan IP/port, Layer 7 berdasarkan content (HTTP headers, URL, cookies)."
    },
    {
        "question": "QoS (Quality of Service) digunakan untuk?",
        "answers": [
            ("Memprioritaskan traffic berdasarkan kebutuhan", True),
            ("Meningkatkan bandwidth total", False),
            ("Mengurangi jumlah perangkat", False),
            ("Mengenkripsi semua traffic", False),
        ],
        "explanation": "QoS mengatur prioritas traffic untuk ensure aplikasi critical (VoIP, video) mendapat bandwidth yang cukup."
    },
    
    # Tambahan IPv6 & Next-Gen
    {
        "question": "Panjang alamat IPv6 adalah?",
        "answers": [
            ("128 bit", True),
            ("32 bit", False),
            ("64 bit", False),
            ("256 bit", False),
        ],
        "explanation": "IPv6 menggunakan alamat 128-bit (vs IPv4 32-bit), menyediakan 340 undecillion unique addresses."
    },
    {
        "question": "Format penulisan alamat IPv6 yang benar adalah?",
        "answers": [
            ("2001:0db8:85a3::8a2e:0370:7334", True),
            ("192.168.1.1", False),
            ("2001.0db8.85a3.8a2e", False),
            (":::", False),
        ],
        "explanation": "IPv6 ditulis dalam 8 grup hexadecimal dipisahkan titik dua, '::' dapat digunakan untuk kompres grup nol berurutan."
    },
    {
        "question": "NAT (Network Address Translation) digunakan untuk?",
        "answers": [
            ("Mentranslate IP private ke public", True),
            ("Mempercepat routing", False),
            ("Enkripsi packet", False),
            ("Kompress data", False),
        ],
        "explanation": "NAT mengkonversi IP private (192.168.x.x) ke public IP, memungkinkan banyak device share satu public IP."
    },
    {
        "question": "Fungsi utama proxy server adalah?",
        "answers": [
            ("Perantara antara client dan internet", True),
            ("Backup data secara otomatis", False),
            ("Antivirus untuk jaringan", False),
            ("Wireless access point", False),
        ],
        "explanation": "Proxy server bertindak sebagai intermediary, menyediakan caching, filtering, dan anonymity untuk client requests."
    },
]


# Global cache untuk menyimpan answers_data per question
_QUESTION_ANSWERS_CACHE: dict[int, list[tuple[str, bool]]] = {}


def generate_questions_indonesia(
    subject_ids: list[int],
    questions_per_subject: int = 25,
) -> list[dict[str, Any]]:
    """Generate question records untuk jaringan komputer SMK dalam Bahasa Indonesia.
    
    Jika jumlah soal yang diminta > jumlah soal template, soal akan diulang secara random.
    
    Note: Answers data di-cache untuk dipakai oleh generate_answers_indonesia() setelah
    question IDs didapat dari database.
    
    Args:
        subject_ids: Database-assigned subject IDs.
        questions_per_subject: Number of questions per subject.
    
    Returns:
        A list of dicts dengan question fields (without answers_data).
    """
    global _QUESTION_ANSWERS_CACHE
    _QUESTION_ANSWERS_CACHE.clear()  # Clear cache untuk seeder run baru
    
    questions: list[dict[str, Any]] = []
    cache_idx = 0  # Index untuk cache (sebelum dapat DB ID)
    
    for subj_id in subject_ids:
        # Ambil soal secara random, bisa berulang jika perlu
        selected_questions = random.choices(NETWORKING_QUESTIONS, k=questions_per_subject)
        
        for idx, q_data in enumerate(selected_questions):
            questions.append({
                "question_subject_id": subj_id,
                "question_description": q_data["question"],
                "question_explanation": q_data["explanation"],
                "question_type": 1,  # Multiple choice single answer
                "question_difficulty": random.randint(2, 4),  # Difficulty 2-4 (SMK level)
                "question_enabled": True,
                "question_position": idx + 1,
                "question_timer": 0,
                "question_fullscreen": False,
                "question_inline_answers": False,
                "question_auto_next": False,
            })
            # Cache answers dengan temporary index
            _QUESTION_ANSWERS_CACHE[cache_idx] = q_data["answers"]
            cache_idx += 1
    
    return questions


def generate_answers_indonesia(
    question_ids: list[int],
    answers_per_question: int = 4,  # Untuk compatibility dengan signature original
) -> list[dict[str, Any]]:
    """Generate answer records untuk soal jaringan komputer Indonesia.
    
    Menggunakan answers data yang sudah di-cache dari generate_questions_indonesia().
    
    Args:
        question_ids: Database-assigned question IDs.
        answers_per_question: Diabaikan, karena kita pakai data dari cache.
    
    Returns:
        A list of dicts dengan answer fields.
    """
    answers: list[dict[str, Any]] = []
    
    for cache_idx, q_id in enumerate(question_ids):
        answers_list = _QUESTION_ANSWERS_CACHE.get(cache_idx, [])
        
        for idx, (answer_text, is_correct) in enumerate(answers_list):
            answers.append({
                "answer_question_id": q_id,
                "answer_description": answer_text,
                "answer_explanation": "",
                "answer_isright": is_correct,
                "answer_enabled": True,
                "answer_position": idx + 1,
                "answer_keyboard_key": None,  # Keyboard shortcut (not used in this implementation)
            })
    
    return answers
