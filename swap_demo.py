#!/usr/bin/env python3
"""0x Swap API Demo for Base Chain"""

import os
import sys
import json
import requests
from web3 import Web3
from eth_account import Account
from dotenv import load_dotenv
from typing import Dict, Optional

load_dotenv()

ZEROX_API_KEY = os.getenv("ZEROX_API_KEY")
WALLET_PRIVATE_KEY = os.getenv("WALLET_PRIVATE_KEY")
BASE_RPC_URL = os.getenv("BASE_RPC_URL", "https://mainnet.base.org")
TAKER_ADDRESS = os.getenv("TAKER_ADDRESS")

BASE_CHAIN_ID = "8453"
ZEROX_API_URL = "https://api.0x.org"

TOKENS = {
    "WETH": "0x4200000000000000000000000000000000000006",
    "USDC": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "DAI": "0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb",
}

sell_ticker = "WETH"
buy_ticker = "USDC"
sell_token = TOKENS[sell_ticker]
buy_token = TOKENS[buy_ticker]
human_sell_amount = 0.00001
sell_amount = str(int(human_sell_amount * 10**18))

HEADERS = {
    "0x-api-key": ZEROX_API_KEY,
    "0x-version": "v2",
}

ERC20_ABI = [
    {
        "constant": False,
        "inputs": [
            {"name": "_spender", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [
            {"name": "_owner", "type": "address"},
            {"name": "_spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
]


def validate_config():
    if not ZEROX_API_KEY:
        raise ValueError("ZEROX_API_KEY not found in .env file")
    if not WALLET_PRIVATE_KEY:
        raise ValueError("WALLET_PRIVATE_KEY not found in .env file")
    if not TAKER_ADDRESS:
        raise ValueError("TAKER_ADDRESS not found in .env file")


def init_web3():
    w3 = Web3(Web3.HTTPProvider(BASE_RPC_URL))
    if not w3.is_connected():
        raise Exception("Failed to connect to Base network")

    account = Account.from_key(WALLET_PRIVATE_KEY)

    print(f"Connected to Base network")
    print(f"Wallet address: {account.address}")
    balance = w3.from_wei(w3.eth.get_balance(account.address), "ether")
    print(f"ETH Balance: {balance} ETH\n")

    return w3, account


def step1_get_indicative_price(
    w3: Web3, account: Account, sell_token: str, buy_token: str, sell_amount: str
) -> Dict:
    print("=" * 80)
    print("STEP 1: Getting Indicative Price")
    print("=" * 80)

    params = {
        "chainId": BASE_CHAIN_ID,
        "sellToken": sell_token,
        "buyToken": buy_token,
        "sellAmount": sell_amount,
        "taker": account.address,
    }

    url = f"{ZEROX_API_URL}/swap/allowance-holder/price"
    print(f"Requesting price for {sell_amount} of {sell_token} -> {buy_token}")

    response = requests.get(url, headers=HEADERS, params=params)

    if response.status_code != 200:
        print(f"Error: {response.status_code}")
        print(response.text)
        raise Exception("Failed to get price")

    price_data = response.json()

    print(f"\nPrice obtained")
    print(f"Buy amount: {price_data.get('buyAmount')}")
    print(f"Estimated gas: {price_data.get('gas')}")
    print(f"Allowance target: {price_data.get('allowanceTarget')}")

    issues = price_data.get("issues", {})
    if issues.get("allowance"):
        print(f"\nALLOWANCE ISSUE:")
        print(f"  Current allowance: {issues['allowance'].get('actual')}")
        print(f"  Spender: {issues['allowance'].get('spender')}")
        print(f"  You need to approve the spender before trading")

    if issues.get("balance"):
        print(f"\nBALANCE ISSUE:")
        print(f"  Token: {issues['balance'].get('token')}")
        print(f"  Current: {issues['balance'].get('actual')}")
        print(f"  Required: {issues['balance'].get('expected')}")

    return price_data


def step2_set_token_allowance(
    w3: Web3,
    account: Account,
    token_address: str,
    spender_address: str,
    amount: Optional[int] = None,
):
    print("\n" + "=" * 80)
    print("STEP 2: Setting Token Allowance")
    print("=" * 80)

    token_contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address), abi=ERC20_ABI
    )

    current_allowance = token_contract.functions.allowance(
        account.address, Web3.to_checksum_address(spender_address)
    ).call()

    print(f"Token: {token_address}")
    print(f"Spender: {spender_address}")
    print(f"Current allowance: {current_allowance}")

    if amount is None:
        amount = 2**256 - 1
        print(f"Approving unlimited amount")
    else:
        print(f"Approving amount: {amount}")

    if current_allowance >= amount:
        print(f"Sufficient allowance exists. Skipping approval.")
        return

    print(f"\nBuilding approval transaction...")

    approve_txn = token_contract.functions.approve(
        Web3.to_checksum_address(spender_address), amount
    ).build_transaction(
        {
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "gas": 100000,
            "gasPrice": w3.eth.gas_price,
        }
    )

    print(f"Signing transaction...")
    signed_txn = w3.eth.account.sign_transaction(approve_txn, WALLET_PRIVATE_KEY)

    print(f"Sending approval transaction...")
    tx_hash = w3.eth.send_raw_transaction(signed_txn.rawTransaction)

    print(f"Waiting for confirmation...")
    print(f"  Transaction hash: {tx_hash.hex()}")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    if receipt["status"] == 1:
        print(f"Approval successful")
        print(f"  Gas used: {receipt['gasUsed']}")
    else:
        print(f"Approval failed")
        raise Exception("Approval transaction failed")


def step3_get_firm_quote(
    w3: Web3, account: Account, sell_token: str, buy_token: str, sell_amount: str
) -> Dict:
    print("\n" + "=" * 80)
    print("STEP 3: Getting Firm Quote")
    print("=" * 80)

    params = {
        "chainId": BASE_CHAIN_ID,
        "sellToken": sell_token,
        "buyToken": buy_token,
        "sellAmount": sell_amount,
        "taker": account.address,
    }

    url = f"{ZEROX_API_URL}/swap/allowance-holder/quote"
    print(f"Requesting firm quote...")

    response = requests.get(url, headers=HEADERS, params=params)

    if response.status_code != 200:
        print(f"Error: {response.status_code}")
        print(response.text)
        raise Exception("Failed to get quote")

    quote_data = response.json()

    print(f"\nQuote obtained")
    print(f"Buy amount: {quote_data.get('buyAmount')}")
    print(f"Estimated gas: {quote_data.get('gas')}")

    transaction = quote_data.get("transaction", {})
    print(f"\nTransaction details:")
    print(f"  To: {transaction.get('to')}")
    print(f"  Value: {transaction.get('value')} wei")
    print(f"  Gas: {transaction.get('gas')}")

    return quote_data


def step4_submit_transaction(
    w3: Web3, account: Account, quote_data: Dict, dry_run: bool = True
):
    print("\n" + "=" * 80)
    print("STEP 4: Submit Transaction")
    print("=" * 80)

    transaction = quote_data.get("transaction", {})

    if not transaction:
        raise Exception("No transaction data in quote")

    tx = {
        "from": account.address,
        "to": Web3.to_checksum_address(transaction["to"]),
        "data": transaction["data"],
        "value": int(transaction.get("value", "0")),
        "gas": int(transaction["gas"]),
        "gasPrice": int(transaction["gasPrice"]),
        "nonce": w3.eth.get_transaction_count(account.address),
        "chainId": int(BASE_CHAIN_ID),
    }

    if dry_run:
        print(f"DRY RUN MODE - Transaction will NOT be sent")
        print(f"\nTransaction that would be sent:")
        print(
            json.dumps(
                {
                    "from": tx["from"],
                    "to": tx["to"],
                    "value": tx["value"],
                    "gas": tx["gas"],
                    "gasPrice": tx["gasPrice"],
                },
                indent=2,
            )
        )
        print(f"\nTo execute, set dry_run=False")
        return None

    print(f"Signing transaction...")
    signed_txn = w3.eth.account.sign_transaction(tx, WALLET_PRIVATE_KEY)

    print(f"Sending transaction...")
    tx_hash = w3.eth.send_raw_transaction(signed_txn.rawTransaction)

    print(f"Transaction sent: {tx_hash.hex()}")
    print(f"Waiting for confirmation...")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    if receipt["status"] == 1:
        print(f"\nSWAP SUCCESSFUL")
        print(f"  Block: {receipt['blockNumber']}")
        print(f"  Gas used: {receipt['gasUsed']}")
        print(f"  https://basescan.org/tx/{tx_hash.hex()}")
    else:
        print(f"\nSWAP FAILED")
        raise Exception("Swap transaction failed")

    return receipt


def run_full_demo(w3: Web3, account: Account, dry_run: bool = True):
    print("\n" + "=" * 80)
    print("0x SWAP API DEMO - Base Chain")
    print("=" * 80 + "\n")

    print(f"Swap Parameters:")
    print(f"  Sell: 0.{human_sell_amount} {sell_ticker} ({sell_token})")
    print(f"  Buy: USDC ({buy_token})")
    print(f"  Chain: Base (Chain ID: {BASE_CHAIN_ID})")
    print(f"  Mode: {'DRY RUN' if dry_run else 'LIVE'}")

    try:
        price_data = step1_get_indicative_price(
            w3,
            account,
            sell_token=sell_token,
            buy_token=buy_token,
            sell_amount=sell_amount,
        )

        allowance_target = price_data.get("allowanceTarget")
        issues = price_data.get("issues", {})

        if issues.get("allowance"):
            print(f"\nAllowance required. Setting approval...")
            step2_set_token_allowance(
                w3,
                account,
                token_address=sell_token,
                spender_address=allowance_target,
                amount=None,
            )
        else:
            print(f"\nNo allowance needed")

        if issues.get("balance"):
            print(f"\nInsufficient balance. Cannot proceed.")
            print(f"  Ensure you have enough {sell_token}")
            return

        quote_data = step3_get_firm_quote(
            w3,
            account,
            sell_token=sell_token,
            buy_token=buy_token,
            sell_amount=sell_amount,
        )

        step4_submit_transaction(w3, account, quote_data, dry_run=dry_run)

        print("\n" + "=" * 80)
        print("DEMO COMPLETED")
        print("=" * 80 + "\n")

    except Exception as e:
        print(f"\nError: {str(e)}")
        import traceback

        traceback.print_exc()


def main():
    dry_run = True

    try:
        validate_config()
        w3, account = init_web3()
        run_full_demo(w3, account, dry_run=dry_run)
    except Exception as e:
        print(f"\nFatal error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
