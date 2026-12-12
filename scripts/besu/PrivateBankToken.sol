// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;
/// Local test only. Minimal allowlist-gated deposit token for a private Besu bank ledger benchmark.
/// Not a Rayls product, not a real deposit token, no value.
contract PrivateBankToken {
    string public constant name = "Local Private Bank Deposit (TEST ONLY)";
    string public constant symbol = "PBD-TEST";
    uint8 public constant decimals = 18;
    address public immutable admin;
    address public auditor;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => bool) public approved;
    event Transfer(address indexed from, address indexed to, uint256 value);
    event ApprovalSet(address indexed wallet, bool ok);
    error NotAdmin();
    error NotApproved(address from, address to);
    error InsufficientBalance();
    constructor(address _auditor) { admin = msg.sender; auditor = _auditor; }
    modifier onlyAdmin() { if (msg.sender != admin) revert NotAdmin(); _; }
    function setApproved(address w, bool ok) external onlyAdmin { approved[w] = ok; emit ApprovalSet(w, ok); }
    function canTransfer(address from, address to) public view returns (bool) { return approved[from] && approved[to]; }
    function mint(address to, uint256 v) external onlyAdmin {
        if (!approved[to]) revert NotApproved(address(0), to);
        totalSupply += v; balanceOf[to] += v; emit Transfer(address(0), to, v);
    }
    function transfer(address to, uint256 v) external returns (bool) {
        if (!canTransfer(msg.sender, to)) revert NotApproved(msg.sender, to);
        if (balanceOf[msg.sender] < v) revert InsufficientBalance();
        balanceOf[msg.sender] -= v; balanceOf[to] += v; emit Transfer(msg.sender, to, v); return true;
    }
}
