"""GEM BidPlus flows: base class and implementations (login, search, catalogue, offer price, documents, EMD/EPBG, verify bid)."""

from flows.base import BaseFlow
from flows.catalogue import CatalogueFlow
from flows.emd_epbg import EmdEpbgFlow
from flows.login import LoginFlow
from flows.offer_price import OfferPriceFlow
from flows.search import SearchFlow
from flows.upload_documents import UploadDocumentsFlow
from flows.verify_bid import VerifyBidFlow

"""Singletons for convenient use without creating an instance each time."""
login_flow = LoginFlow()
search_flow = SearchFlow()
catalogue_flow = CatalogueFlow()
offer_price_flow = OfferPriceFlow()
upload_documents_flow = UploadDocumentsFlow()
emd_epbg_flow = EmdEpbgFlow()
verify_bid_flow = VerifyBidFlow()

"""Map flow_id (from detector) -> flow instance for smart run by current step"""
FLOW_RUNNERS = {
    "catalogue": catalogue_flow,
    "offer_price": offer_price_flow,
    "upload_documents": upload_documents_flow,
    "emd_epbg": emd_epbg_flow,
    "verify_bid": verify_bid_flow,
}

__all__ = [
    "BaseFlow",
    "LoginFlow",
    "SearchFlow",
    "CatalogueFlow",
    "OfferPriceFlow",
    "UploadDocumentsFlow",
    "EmdEpbgFlow",
    "VerifyBidFlow",
    "login_flow",
    "search_flow",
    "catalogue_flow",
    "offer_price_flow",
    "upload_documents_flow",
    "emd_epbg_flow",
    "verify_bid_flow",
    "FLOW_RUNNERS",
]
