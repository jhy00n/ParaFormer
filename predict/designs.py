# D1-D9 and D10-D13 of the paper
TRAIN_DESIGNS = ['spi_top', 'usbf_top', 'aes_cipher_top', 'fpu', 'wb_conmax_top',
                 'eth_top', 'ldpc_decoder_802_3an', 'des3', 'mpeg2_top']
TEST_DESIGNS = ['pci_bridge32', 'keccak', 'vga_enh_top', 'tate_pairing']


def print_averages(rows):
    """Prints the Train avg. and Test avg. rows of Tables 2 and 4 of the paper, the plain mean over the designs."""
    for name, designs in (('Train avg.', TRAIN_DESIGNS), ('Test avg.', TEST_DESIGNS)):
        values = [rows[design] for design in designs if design in rows]
        if values:
            label = name if len(values) == len(designs) else f'{name} ({len(values)} of {len(designs)} designs)'
            print(label + '\t' + '\t'.join(f'{sum(column) / len(values):.4f}' for column in zip(*values)))
